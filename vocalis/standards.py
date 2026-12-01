"""ALL audio-standard numbers live here (and only here).

When the lead sends the final ranges, edit this file - nothing else needs to change.

Two profiles exist because the two specs in the project docs overlap but do not agree:
  * "lead"  - the lead's checker: integrated loudness -18..-16 LUFS (default).
  * "acx"   - audiobook style: RMS -23..-18 dB, peak not above -3 dB.
Both share: 44.1 kHz, mono, MP3 192 kbps CBR / WAV 16-bit, noise floor <= -60 dB,
1-5 s of silence at the start and 3.5-5 s at the end, <= 60 min per file.
A speech file can usually not satisfy "-18..-16 LUFS" and "RMS <= -18 dB" at the same time
(RMS runs about 0.5-1 dB above LUFS for speech), so each profile treats its own meter as
required and reports the other one as information.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Standard:
    name: str
    label: str
    primary: str                      # "lufs" or "rms": the meter the mastering aims at
    # Format
    sample_rate: int = 44100
    mp3_bitrate_kbps: int = 192       # CBR
    channels: int = 1
    # Loudness (dB)
    lufs_min: float = -18.0
    lufs_max: float = -16.0
    lufs_target: float = -17.0
    rms_min: float = -23.0
    rms_max: float = -18.0
    rms_target: float = -20.5
    # Peak (dBFS, true peak)
    tp_max: float = -3.0              # must not be above (both specs agree)
    tp_min: float = -4.0              # mastering sheet: -4..-1; below this only warns
    tp_ceiling: float = -3.5          # limiter target (leaves room for MP3 overshoot)
    # Noise / silence
    noise_floor_max: float = -60.0
    silence_threshold_db: float = -60.0
    room_tone_db: float = -72.0       # level of the quiet padding (below the -60 dB threshold)
    start_silence_min: float = 1.0
    start_silence_target: float = 1.25
    start_silence_max: float = 5.0
    end_silence_min: float = 3.5
    end_silence_target: float = 4.0
    end_silence_max: float = 5.0
    # Structure
    max_file_minutes: float = 60.0      # requirements doc: 60 min per file at most
    gap_seconds: float = 0.30         # pause between text chunks


LEAD = Standard(name="lead", label="Lead's checker (LUFS -18 to -16)", primary="lufs")
# ACX / Audible: 0.5-1 s of room tone at the start, 1-5 s at the end (checked on the ACX help page via public summaries;
# the platform page is the authority). 120 min per file is ACX's limit; this tool keeps the 60-minute limit from the requirements doc.
ACX = Standard(name="acx", label="ACX / Audible (RMS -23 to -18 dB)", primary="rms",
               start_silence_min=0.5, start_silence_target=0.75, start_silence_max=1.0,
               end_silence_min=1.0, end_silence_target=2.0, end_silence_max=5.0)

PROFILES = {"lead": LEAD, "acx": ACX}
DEFAULT_PROFILE = "lead"


def get_standard(name: str | None) -> Standard:
    return PROFILES.get(name or DEFAULT_PROFILE, LEAD)


# ---- Audiobook cover image rules (ACX-style defaults; CONFIRM against the platform's current page) ----
COVER = dict(
    formats=("JPEG", "PNG"),
    min_px=2400, max_px=3200,          # square, between these sizes
    color_mode="RGB",                  # not CMYK / greyscale / palette
    max_mb=10.0,
    min_dpi=72,                        # warning only (many files have no DPI tag)
)
