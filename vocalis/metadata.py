"""Metadata-only log. Records FACTS ABOUT a job (timings, sizes, loudness), never its content.

Allowed keys are whitelisted here, so text, file names, IP addresses etc. cannot slip in.
Turn it off completely with VOCALIS_METADATA=off.
"""
import json
import threading
from datetime import datetime, timezone

from .config import get_settings

ALLOWED = {"job_id", "timestamp", "status", "error_code", "engine", "voice", "language", "speed", "input_type",
           "characters", "output_format", "profile", "parts", "audio_seconds", "queue_wait_s", "run_s", "rtf",
           "lufs", "rms_db", "true_peak_db", "verifier_passed", "translated", "tracks", "audiobook_mode", "channels", "app_version"}
_lock = threading.Lock()


def record(**fields) -> None:
    s = get_settings()
    if not s.metadata:
        return
    row = {k: v for k, v in fields.items() if k in ALLOWED}
    row["timestamp"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        s.home.mkdir(parents=True, exist_ok=True)
        with _lock, open(s.home / "metadata.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError:
        pass   # logging must never break a job
