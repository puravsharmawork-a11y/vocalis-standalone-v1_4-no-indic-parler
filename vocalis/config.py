"""Runtime settings. Everything can be overridden with environment variables (VOCALIS_*)."""
import os
from dataclasses import dataclass
from pathlib import Path


def _env(name: str, default: str) -> str:
    return os.environ.get(f"VOCALIS_{name}", default)


@dataclass(frozen=True)
class Settings:
    host: str
    port: int
    home: Path              # only used for the metadata log (never for text or audio)
    engines: str            # "auto" or comma list: kokoro,espeak,mock
    retention_seconds: int  # how long finished audio waits in RAM before auto-delete
    max_chars: int
    max_upload_mb: int
    workers: int
    metadata: bool
    open_browser: bool


def get_settings() -> Settings:
    return Settings(
        host="127.0.0.1",  # local only. Never change this to 0.0.0.0 on a shared network.
        port=int(_env("PORT", "8765")),
        home=Path(_env("HOME_DIR", str(Path.home() / ".vocalis"))),
        engines=_env("ENGINES", "auto"),
        retention_seconds=int(_env("RETENTION_SECONDS", "900")),
        max_chars=int(_env("MAX_CHARS", "2000000")),
        max_upload_mb=int(_env("MAX_UPLOAD_MB", "25")),
        workers=max(1, int(_env("WORKERS", "1"))),
        metadata=_env("METADATA", "on").lower() not in ("off", "0", "false", "no"),
        open_browser=_env("OPEN_BROWSER", "on").lower() not in ("off", "0", "false", "no"),
    )
