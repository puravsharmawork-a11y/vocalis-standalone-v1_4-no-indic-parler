"""Audio effects: EQ, compressor, de-esser, noise reduction, pitch shift, fades. numpy/scipy only
(no GPL audio libraries, so the licence stays simple). All functions take/return mono float32."""
import numpy as np
from scipy.ndimage import minimum_filter1d, uniform_filter1d
from scipy.signal import butter, resample_poly, sosfilt, stft, istft

EPS = 1e-9


# ---------------- EQ (RBJ biquads) ----------------
def _shelf(sr, f0, gain_db, high: bool):
    A = 10 ** (gain_db / 40)
    w = 2 * np.pi * f0 / sr
    cw, sw = np.cos(w), np.sin(w)
    alpha = sw / 2 * np.sqrt(2)           # slope S = 1
    sq = 2 * np.sqrt(A) * alpha
    if high:
        b = [A * ((A + 1) + (A - 1) * cw + sq), -2 * A * ((A - 1) + (A + 1) * cw), A * ((A + 1) + (A - 1) * cw - sq)]
        a = [(A + 1) - (A - 1) * cw + sq, 2 * ((A - 1) - (A + 1) * cw), (A + 1) - (A - 1) * cw - sq]
    else:
        b = [A * ((A + 1) - (A - 1) * cw + sq), 2 * A * ((A - 1) - (A + 1) * cw), A * ((A + 1) - (A - 1) * cw - sq)]
        a = [(A + 1) + (A - 1) * cw + sq, -2 * ((A - 1) + (A + 1) * cw), (A + 1) + (A - 1) * cw - sq]
    return np.array([np.r_[b, a] / a[0]])


def _peak(sr, f0, gain_db, q=0.7):
    A = 10 ** (gain_db / 40)
    w = 2 * np.pi * f0 / sr
    alpha = np.sin(w) / (2 * q)
    cw = np.cos(w)
    b = [1 + alpha * A, -2 * cw, 1 - alpha * A]
    a = [1 + alpha / A, -2 * cw, 1 - alpha / A]
    return np.array([np.r_[b, a] / a[0]])


def equalize(x, sr, bass_db=0.0, mid_db=0.0, treble_db=0.0):
    """Bass = low shelf 150 Hz, Mid = peak 1 kHz, Treble = high shelf 6 kHz."""
    y = x.astype("float64")
    for gain, sos in ((bass_db, lambda g: _shelf(sr, 150, g, False)), (mid_db, lambda g: _peak(sr, 1000, g)),
                      (treble_db, lambda g: _shelf(sr, 6000, g, True))):
        if abs(gain) > 0.05:
            y = sosfilt(sos(gain), y)
    return y.astype("float32")


# ---------------- dynamics ----------------
def _smooth_gain(red_db, sr, attack_ms, release_ms):
    """red_db: gain reduction in dB (>=0). Fast attack (min filter), slower release (average)."""
    att = max(1, int(sr * attack_ms / 1000))
    rel = max(1, int(sr * release_ms / 1000))
    g = -red_db
    g = minimum_filter1d(g, size=2 * att + 1, mode="nearest")      # look-ahead: dip before the peak
    return uniform_filter1d(g, size=rel | 1, mode="nearest")


def compress(x, sr, amount="light"):
    """Gentle feed-forward compressor; evens out loud and soft words."""
    if amount == "off":
        return x
    thr, ratio = {"light": (-24.0, 2.0), "medium": (-28.0, 3.0), "strong": (-32.0, 4.0)}[amount]
    env = uniform_filter1d(np.abs(x).astype("float64"), size=max(1, int(sr * 0.01)))
    lvl = 20 * np.log10(np.maximum(env, EPS))
    red = np.maximum(lvl - thr, 0) * (1 - 1 / ratio)
    g = _smooth_gain(red, sr, 5, 80)
    return (x * 10 ** (g / 20)).astype("float32")


def deess(x, sr, amount="light"):
    """Lowers the 5-9 kHz band only when it gets harsh (s, sh, ch sounds)."""
    if amount == "off" or sr < 16000:
        return x
    hi = min(9000, sr * 0.45)
    sos = butter(4, [5000, hi], btype="band", fs=sr, output="sos")
    band = sosfilt(sos, x.astype("float64"))
    env = np.sqrt(np.maximum(uniform_filter1d(band ** 2, size=max(1, int(sr * 0.005))), 0.0))
    lvl = 20 * np.log10(np.maximum(env, EPS))
    active = lvl[lvl > -70]
    if len(active) < 100:
        return x
    maxred, margin = (6.0, 4.0) if amount == "light" else (10.0, 1.0)
    thr = np.percentile(active, 70) + margin
    red = np.minimum(np.maximum(lvl - thr, 0) * 0.7, maxred)
    g = _smooth_gain(red, sr, 2, 25)
    return (x - band + band * 10 ** (g / 20)).astype("float32")


def denoise(x, sr, strength="light"):
    """Spectral gate: learns the noise from the quietest frames and turns it down."""
    if strength == "off" or len(x) < 4096:
        return x
    alpha, floor = (1.2, 0.35) if strength == "light" else (2.0, 0.12)
    n = 1024
    f, t, Z = stft(x.astype("float64"), fs=sr, nperseg=n, noverlap=n * 3 // 4)
    mag = np.abs(Z)
    energy = mag.sum(axis=0)
    quiet = energy <= np.percentile(energy, 10)
    noise = mag[:, quiet].mean(axis=1, keepdims=True) if quiet.any() else mag.min(axis=1, keepdims=True)
    mask = np.clip((mag - alpha * noise) / np.maximum(mag, EPS), floor, 1.0)
    mask = uniform_filter1d(mask, size=3, axis=1)
    _, y = istft(Z * mask, fs=sr, nperseg=n, noverlap=n * 3 // 4)
    y = y[: len(x)]
    if len(y) < len(x):
        y = np.pad(y, (0, len(x) - len(y)))
    return y.astype("float32")


def fade(x, sr, in_ms=0.0, out_ms=0.0):
    y = x.copy()
    a, b = int(sr * in_ms / 1000), int(sr * out_ms / 1000)
    if a > 0:
        a = min(a, len(y))
        y[:a] *= np.linspace(0, 1, a, dtype="float32")
    if b > 0:
        b = min(b, len(y))
        y[-b:] *= np.linspace(1, 0, b, dtype="float32")
    return y


# ---------------- pitch (phase vocoder) ----------------
def time_stretch(x, rate, n_fft=2048, hop=512):
    """rate > 1 = faster/shorter, rate < 1 = slower/longer, pitch unchanged."""
    win = np.hanning(n_fft)
    pad = np.pad(x.astype("float64"), (n_fft // 2, n_fft // 2))
    nfr = 1 + (len(pad) - n_fft) // hop
    idx = np.arange(n_fft)[None, :] + hop * np.arange(nfr)[:, None]
    S = np.fft.rfft(pad[idx] * win, axis=1).T                      # bins x frames
    steps = np.arange(0, S.shape[1] - 1, rate)
    adv = hop * np.linspace(0, np.pi, S.shape[0])
    phase = np.angle(S[:, 0])
    out = np.empty((S.shape[0], len(steps)), dtype="complex128")
    S = np.pad(S, ((0, 0), (0, 2)))
    for k, st in enumerate(steps):
        i, a = int(st), st % 1
        c0, c1 = S[:, i], S[:, i + 1]
        out[:, k] = ((1 - a) * np.abs(c0) + a * np.abs(c1)) * np.exp(1j * phase)
        d = np.angle(c1) - np.angle(c0) - adv
        d -= 2 * np.pi * np.round(d / (2 * np.pi))
        phase += adv + d
    frames = np.fft.irfft(out.T, n=n_fft, axis=1) * win
    y = np.zeros(hop * (len(steps) - 1) + n_fft)
    wsum = np.zeros_like(y)
    for k in range(len(steps)):
        y[k * hop:k * hop + n_fft] += frames[k]
        wsum[k * hop:k * hop + n_fft] += win ** 2
    y = y / np.maximum(wsum, 1e-6)
    return y[n_fft // 2: len(y) - n_fft // 2].astype("float32")


def pitch_shift(x, sr, semitones):
    if abs(semitones) < 0.05 or len(x) < 4096:
        return x
    r = 2 ** (semitones / 12)
    stretched = time_stretch(x, 1 / r)                              # longer by r, same pitch
    y = resample_poly(stretched.astype("float64"), 1000, int(round(1000 * r)))   # play r times faster
    if len(y) > len(x):
        y = y[: len(x)]
    return y.astype("float32")
