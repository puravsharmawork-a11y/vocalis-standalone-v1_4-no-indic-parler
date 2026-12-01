"""Check any audio file against the standard and print PASS / FAIL like the lead's checker."""
import io
from dataclasses import dataclass, field

import numpy as np
import soundfile as sf

from . import mastering as m
from .standards import Standard

_BR1 = [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 0]
_BR2 = [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160, 0]
_SR = {3: [44100, 48000, 32000], 2: [22050, 24000, 16000], 0: [11025, 12000, 8000]}


def mp3_bitrates(data: bytes) -> set[int]:
    """Walk MPEG Layer III frame headers; one bitrate everywhere = CBR."""
    i = 0
    if data[:3] == b"ID3" and len(data) > 10:
        i = 10 + ((data[6] & 0x7F) << 21 | (data[7] & 0x7F) << 14 | (data[8] & 0x7F) << 7 | (data[9] & 0x7F))
    rates: set[int] = set()
    n = len(data)
    while i + 4 <= n:
        if data[i] == 0xFF and (data[i + 1] & 0xE0) == 0xE0:
            ver, layer = (data[i + 1] >> 3) & 3, (data[i + 1] >> 1) & 3
            bri, sri, pad = (data[i + 2] >> 4) & 15, (data[i + 2] >> 2) & 3, (data[i + 2] >> 1) & 1
            if ver == 1 or layer != 1 or bri in (0, 15) or sri == 3:
                i += 1
                continue
            br = (_BR1 if ver == 3 else _BR2)[bri]
            sr = _SR[ver][sri]
            flen = (144 if ver == 3 else 72) * br * 1000 // sr + pad
            rates.add(br)
            i += max(flen, 4)
        else:
            i += 1
    return rates


@dataclass
class Check:
    name: str
    value: str
    requirement: str
    status: str            # PASS | FAIL | WARN | INFO
    message: str = ""
    required: bool = True

    def to_dict(self):
        return self.__dict__.copy()


@dataclass
class Report:
    checks: list[Check] = field(default_factory=list)
    metrics: dict = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return all(c.status != "FAIL" for c in self.checks)

    def to_dict(self):
        return {"passed": self.passed, "checks": [c.to_dict() for c in self.checks], "metrics": self.metrics}

    @classmethod
    def from_dict(cls, d: dict) -> "Report":
        return cls([Check(**c) for c in d["checks"]], d["metrics"])

    def to_text(self) -> str:
        lines = [f"[{c.status}] {c.name}: {c.value}  (needs {c.requirement})" + (f"  - {c.message}" if c.message else "")
                 for c in self.checks]
        lines.append("RESULT: " + ("PASS" if self.passed else "FAIL"))
        return "\n".join(lines)


def _lead_trail_silence(x: np.ndarray, sr: int, thr: float) -> tuple[float, float]:
    w = m.window_rms_db(x, sr, 0.01)
    loud = np.where(w > thr)[0]
    if len(loud) == 0:
        return len(x) / sr, len(x) / sr
    return float(loud[0] * 0.01), float((len(w) - 1 - loud[-1]) * 0.01 + (len(x) - len(w) * int(sr * 0.01)) / sr)


def _clip_runs(x: np.ndarray) -> int:
    hit = (np.abs(x) >= 0.9995).any(axis=1).astype("int8")
    if not hit.any():
        return 0
    d = np.diff(np.concatenate([[0], hit, [0]]))
    starts, ends = np.where(d == 1)[0], np.where(d == -1)[0]
    return int(((ends - starts) >= 3).sum())          # 3+ samples in a row stuck at full scale = clipping


def _noise_floor(x: np.ndarray, sr: int) -> float:
    w = m.window_rms_db(x, sr, 0.05)                      # 50 ms frames, quietest 250 ms stretch
    if len(w) < 5:
        return float(w.min())
    energy = 10 ** (w / 10)
    roll = np.convolve(energy, np.ones(5) / 5, mode="valid")
    return float(10 * np.log10(max(roll.min(), m.EPS)))


def analyze(data: bytes, std: Standard, expected_channels: int | None = None, max_minutes: float | None = None) -> Report:
    r = Report()
    try:
        info = sf.info(io.BytesIO(data))
        x, sr = sf.read(io.BytesIO(data), dtype="float32", always_2d=True)
    except Exception as e:
        raise ValueError("That does not look like a readable audio file (WAV, MP3 or OGG).") from e
    channels = x.shape[1]
    mono = x.mean(axis=1) if channels > 1 else x[:, 0]
    multi = x if channels > 1 else mono
    fmt = info.format.upper()
    dur = len(mono) / sr

    lufs = m.lufs(multi, sr)
    rms = m.rms_db(x.ravel())
    tp = max(m.true_peak_db(np.ascontiguousarray(x[:, c])) for c in range(channels))
    clip_runs = _clip_runs(x)
    nf = _noise_floor(mono, sr)
    s0, s1 = _lead_trail_silence(mono, sr, std.silence_threshold_db)
    r.metrics = dict(duration_s=round(dur, 2), sample_rate=sr, channels=channels, format=fmt,
                     lufs=round(lufs, 2), rms_db=round(rms, 2), true_peak_db=round(tp, 2),
                     noise_floor_db=round(nf, 2), clipped_runs=clip_runs, start_silence_s=round(s0, 2), end_silence_s=round(s1, 2))

    add = r.checks.append
    # --- format
    if fmt == "MP3":
        br = mp3_bitrates(data)
        ok = len(br) == 1 and min(br) >= std.mp3_bitrate_kbps
        val = (f"MP3 {next(iter(br))} kbps CBR" if len(br) == 1 else f"MP3 VBR/mixed {sorted(br)} kbps") if br else "MP3 (bitrate unreadable)"
        add(Check("Format", val, f"MP3 >= {std.mp3_bitrate_kbps} kbps CBR", "PASS" if ok else "FAIL",
                  "" if ok else "MP3 must be constant bitrate at the required rate"))
        r.metrics["mp3_bitrates"] = sorted(br)
    elif fmt == "WAV":
        ok = info.subtype == "PCM_16"
        add(Check("Format", f"WAV {info.subtype}", "WAV 16-bit PCM", "PASS" if ok else "FAIL",
                  "" if ok else "WAV must be 16-bit"))
    elif fmt == "FLAC":
        add(Check("Format", f"FLAC {info.subtype}", "lossless 16-bit", "PASS" if info.subtype == "PCM_16" else "WARN", required=False))
    else:
        add(Check("Format", fmt, "MP3 or WAV", "WARN", "This format is not part of the standard", required=False))
    add(Check("Sample rate", f"{sr} Hz", f"{std.sample_rate} Hz", "PASS" if sr == std.sample_rate else "FAIL",
              "" if sr == std.sample_rate else f"Sample rate is {sr} Hz, should be {std.sample_rate} Hz"))
    want = expected_channels or channels            # mono or stereo is fine, as long as it is one or the other
    name = lambda n: "mono" if n == 1 else "stereo" if n == 2 else f"{n} channels"
    add(Check("Channels", name(channels), name(want) + " (all mono or all stereo)",
              "PASS" if channels == want and channels in (1, 2) else "FAIL"))

    # --- loudness
    def band(name, v, lo, hi, required, unit="dB"):
        ok = lo <= v <= hi
        status = "PASS" if ok else ("FAIL" if required else "INFO")
        msg = "" if ok else (f"{name} is {v:.1f}{unit}, should be {lo:g} to {hi:g}" + ("" if required else " (not required by this profile)"))
        add(Check(name, f"{v:.1f} {unit}", f"{lo:g} to {hi:g} {unit}", status, msg, required))

    band("Integrated loudness (LUFS)", lufs, std.lufs_min, std.lufs_max, std.primary == "lufs", "LUFS")
    band("RMS level", rms, std.rms_min, std.rms_max, std.primary == "rms")
    ok = tp <= std.tp_max
    add(Check("True peak", f"{tp:.1f} dBFS", f"not above {std.tp_max:g} dBFS", "PASS" if ok else "FAIL",
              "" if ok else f"True peak is {tp:.1f} dBFS, should not be above {std.tp_max:g}"))
    if ok and tp < std.tp_min:
        add(Check("Peak window", f"{tp:.1f} dBFS", f"{std.tp_min:g} to -1 dBFS (mastering sheet)", "WARN",
                  "Quieter than the mastering sheet's peak window", required=False))
    add(Check("Clipping / distortion", "none" if clip_runs == 0 else f"{clip_runs} clipped stretches", "no clipping",
              "PASS" if clip_runs == 0 else "FAIL", "" if clip_runs == 0 else "Samples hit full scale (digital clipping)"))
    ok = nf <= std.noise_floor_max
    add(Check("Noise floor", f"{nf:.1f} dB", f"at or below {std.noise_floor_max:g} dB", "PASS" if ok else "FAIL",
              "" if ok else f"Noise floor is {nf:.1f} dB, should be {std.noise_floor_max:g} or lower"))
    thr = f"{std.silence_threshold_db:g} dB"
    ok = std.start_silence_min <= s0 <= std.start_silence_max
    add(Check("Silence at start", f"{s0:.2f} s", f"{std.start_silence_min:g}-{std.start_silence_max:g} s at {thr}",
              "PASS" if ok else "FAIL", "" if ok else f"Start silence {s0:.2f}s is outside {std.start_silence_min:g}-{std.start_silence_max:g}s at {thr}"))
    ok = std.end_silence_min <= s1 <= std.end_silence_max
    add(Check("Silence at end", f"{s1:.2f} s", f"{std.end_silence_min:g}-{std.end_silence_max:g} s at {thr}",
              "PASS" if ok else "FAIL", "" if ok else f"End silence {s1:.2f}s is outside {std.end_silence_min:g}-{std.end_silence_max:g}s at {thr}"))
    limit = std.max_file_minutes if max_minutes is None else max_minutes
    ok = dur / 60 <= limit
    add(Check("File length", f"{dur / 60:.1f} min", f"{limit:g} min at most", "PASS" if ok else "FAIL"))
    return r
