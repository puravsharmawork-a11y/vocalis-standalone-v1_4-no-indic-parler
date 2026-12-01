"""Turn raw engine audio into a file that meets the audio standard.

Pipeline: trim -> room-tone gaps -> resample to 44.1 kHz -> loudness (LUFS or RMS) ->
look-ahead true-peak limiter -> silence padding -> encode.  All in memory.
"""
import io
import threading
import wave
from math import gcd

import numpy as np
import pyloudnorm as pyln
import soundfile as sf
from scipy.ndimage import minimum_filter1d, uniform_filter1d
from scipy.signal import resample_poly

from . import dsp
from .standards import Standard

EPS = 1e-12
BLOCK = 1 << 20      # samples per block when oversampling (keeps memory low)
MARGIN = 1024


def db(x: float) -> float:
    return float(20.0 * np.log10(max(float(x), EPS)))


def rms_db(x: np.ndarray) -> float:
    if len(x) == 0:
        return -120.0
    return db(np.sqrt(np.mean(np.square(x.astype("float64")))))


def resample(x: np.ndarray, sr_in: int, sr_out: int) -> np.ndarray:
    if sr_in == sr_out:
        return x.astype("float32")
    g = gcd(sr_in, sr_out)
    return resample_poly(x.astype("float64"), sr_out // g, sr_in // g).astype("float32")


def window_rms_db(x: np.ndarray, sr: int, win_s: float) -> np.ndarray:
    n = max(1, int(sr * win_s))
    frames = len(x) // n
    if frames == 0:
        return np.array([rms_db(x)])
    sq = np.square(x[: frames * n].astype("float64")).reshape(frames, n).mean(axis=1)
    return 10.0 * np.log10(np.maximum(sq, EPS))


def room_tone(n: int, level_db: float, seed: int = 7) -> np.ndarray:
    """Very quiet noise instead of digital zero (digital silence can fail 'noise floor' tools)."""
    rng = np.random.default_rng(seed)
    noise = rng.standard_normal(n)
    noise *= 10 ** (level_db / 20) / max(np.sqrt(np.mean(noise ** 2)), EPS)
    return noise.astype("float32")


def trim_silence(x: np.ndarray, sr: int, thr_db: float = -50.0) -> np.ndarray:
    w = window_rms_db(x, sr, 0.01)
    idx = np.where(w > thr_db)[0]
    if len(idx) == 0:
        return x[:0]
    n = int(sr * 0.01)
    y = x[idx[0] * n:(idx[-1] + 1) * n].copy()
    f = min(len(y) // 2, int(sr * 0.004))      # 4 ms fades stop clicks at the cut points
    if f > 0:
        ramp = np.linspace(0, 1, f, dtype="float32")
        y[:f] *= ramp
        y[-f:] *= ramp[::-1]
    return y


def assemble(pieces: list, std: Standard) -> np.ndarray:
    """pieces: list of (audio_or_None, sample_rate, pause_after_seconds). Each piece is trimmed and resampled, then placed on a
    timeline. A negative pause makes the next piece overlap this one (an interruption). Silence is filled with room tone later."""
    sr = std.sample_rate
    placed, pos = [], 0
    for audio, sr_in, pause in pieces:
        t = np.zeros(0, "float32")
        if audio is not None and len(audio):
            t = trim_silence(np.asarray(audio, dtype="float32"), sr_in)
            if len(t):
                t = resample(t, sr_in, sr)
        start = max(0, pos)
        placed.append((start, t))
        pos = start + len(t) + int(max(min(pause, 5.0), -1.5) * sr)
    total = max((st + len(t) for st, t in placed if len(t)), default=0)
    if total == 0:
        raise ValueError("The engine produced no audio.")
    out = np.zeros(total, dtype="float32")
    for st, t in placed:
        if len(t):
            out[st:st + len(t)] += t
    return out


# ---------- measurement ----------
def _env4(x: np.ndarray) -> np.ndarray:
    """Per-sample max of the 4x-oversampled absolute signal = true-peak envelope (float32)."""
    n = len(x)
    out = np.empty(n, dtype="float32")
    for a in range(0, n, BLOCK):
        b = min(n, a + BLOCK)
        lo, hi = max(0, a - MARGIN), min(n, b + MARGIN)
        up = np.abs(resample_poly(x[lo:hi].astype("float64"), 4, 1))
        up = up[: (hi - lo) * 4].reshape(hi - lo, 4).max(axis=1)
        out[a:b] = up[a - lo:a - lo + (b - a)]
    return out


def true_peak_db(x: np.ndarray) -> float:
    return db(_env4(x).max()) if len(x) else -120.0


def lufs(x: np.ndarray, sr: int) -> float:
    """Integrated loudness. x is (n,) mono or (n, 2) stereo (a stereo file reads 3 dB louder than the same mono)."""
    n = x.shape[0]
    if n < int(0.5 * sr):
        x = np.concatenate([x, np.zeros((int(0.5 * sr) - n,) + x.shape[1:], dtype=x.dtype)])
    return float(pyln.Meter(sr).integrated_loudness(x.astype("float64")))


# ---------- processing ----------
def limit(x: np.ndarray, ceiling_db: float, sr: int, lookahead_ms: float = 5.0) -> np.ndarray:
    """Look-ahead limiter working on the oversampled envelope, so true peaks stay under the ceiling."""
    ceil = 10 ** (ceiling_db / 20)
    env = _env4(x)
    need = np.minimum(1.0, ceil / np.maximum(env, 1e-9)).astype("float32")
    if need.min() >= 1.0:
        return x
    size = 2 * max(1, int(sr * lookahead_ms / 1000)) + 1
    g = minimum_filter1d(need, size=size, mode="nearest")
    g = uniform_filter1d(g, size=size, mode="nearest")
    y = (x * g).astype("float32")
    for _ in range(8):                           # safety net: trim any residual overshoot
        tp = true_peak_db(y)
        if tp <= ceiling_db + 0.01:
            break
        y = (y * 10 ** ((ceiling_db - tp - 0.02) / 20)).astype("float32")
    return y


def build_master(speech: np.ndarray, std: Standard, ceiling_db: float | None = None, normalize: bool = True,
                 gain_db: float = 0.0, channels: int = 1, fade_in_ms: float = 0.0, fade_out_ms: float = 0.0):
    """Loudness-normalise (or just apply gain), limit, fade, add start/end silence.
    Returns (audio, applied_gain_db). audio is (n,) for mono or (n, 2) for stereo."""
    sr = std.sample_rate
    ceiling = std.tp_ceiling if ceiling_db is None else ceiling_db
    start = room_tone(int(std.start_silence_target * sr), std.room_tone_db, seed=3)
    end = room_tone(int(std.end_silence_target * sr), std.room_tone_db, seed=5)
    floor = room_tone(len(speech), std.room_tone_db, seed=9)

    def stereo(a):
        return np.stack([a, a], axis=1) if channels == 2 else a

    def measure(full: np.ndarray) -> float:
        return lufs(stereo(full), sr) if std.primary == "lufs" else rms_db(full)

    def assemble_full(y):
        y = dsp.fade(y + floor, sr, fade_in_ms, fade_out_ms)       # floor fills digital silence inside the speech
        return np.concatenate([start, y, end])

    if not normalize:                                            # manual: only the gain slider + peak safety
        y = limit((speech * 10 ** (gain_db / 20)).astype("float32"), ceiling, sr)
        return stereo(assemble_full(y)).astype("float32"), float(gain_db)

    target = (std.lufs_target if std.primary == "lufs" else std.rms_target) + gain_db
    cur = measure(np.concatenate([start, speech, end]))
    if not np.isfinite(cur) or cur < -100:
        raise ValueError("The audio is silent.")
    gain = target - cur
    full = speech
    for _ in range(10):                                          # limiter changes loudness a bit, so iterate
        y = limit((speech * 10 ** (gain / 20)).astype("float32"), ceiling, sr)
        full = assemble_full(y)
        err = target - measure(full)
        if abs(err) < 0.08:
            break
        gain += err
    return stereo(full).astype("float32"), float(gain)


# ---------- encoding ----------
def to_int16(x: np.ndarray) -> np.ndarray:
    if x.dtype == np.int16:
        return x
    return (np.clip(x, -1.0, 1.0) * 32767.0).round().astype("<i2")


def encode(samples: np.ndarray, fmt: str, std: Standard) -> bytes:
    pcm = to_int16(samples)
    ch = 1 if pcm.ndim == 1 else pcm.shape[1]
    if fmt == "mp3":
        import lameenc

        enc = lameenc.Encoder()
        enc.set_bit_rate(std.mp3_bitrate_kbps)       # constant bitrate (CBR)
        enc.set_in_sample_rate(std.sample_rate)
        enc.set_out_sample_rate(std.sample_rate)
        enc.set_channels(ch)
        enc.set_quality(2)
        return bytes(enc.encode(np.ascontiguousarray(pcm).tobytes()) + enc.flush())
    if fmt == "wav":                                   # plain Python: no native library, cannot crash
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(ch)
            w.setsampwidth(2)
            w.setframerate(std.sample_rate)
            w.writeframes(np.ascontiguousarray(pcm).astype("<i2").tobytes())
        return buf.getvalue()
    kw = {"flac": ("FLAC", "PCM_16"), "ogg": ("OGG", "VORBIS")}.get(fmt)
    if kw is None:
        raise ValueError(f"Unknown format: {fmt}")

    def write() -> bytes:
        buf = io.BytesIO()
        sf.write(buf, pcm, std.sample_rate, format=kw[0], subtype=kw[1])
        return buf.getvalue()

    return _with_big_stack(write)


def _with_big_stack(fn):
    """Run fn in a thread with a 64 MB stack. On Windows the FLAC/OGG encoders in libsndfile crashed the whole program
    with 'stack overflow' on the default stack (seen in a GitHub Windows build)."""
    out: dict = {}

    def target():
        try:
            out["v"] = fn()
        except BaseException as e:                      # re-raised in the caller's thread
            out["e"] = e

    old = threading.stack_size()
    try:
        threading.stack_size(64 * 1024 * 1024)
    except (ValueError, RuntimeError):
        return fn()
    try:
        t = threading.Thread(target=target)
        t.start()
    finally:
        threading.stack_size(old)
    t.join()
    if "e" in out:
        raise out["e"]
    return out["v"]


CONTENT_TYPES = {"mp3": "audio/mpeg", "wav": "audio/wav", "flac": "audio/flac", "ogg": "audio/ogg"}
