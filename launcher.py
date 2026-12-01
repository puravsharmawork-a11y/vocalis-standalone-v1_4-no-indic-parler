"""Entry point used by PyInstaller (and handy for `python launcher.py`)."""
import multiprocessing
import os
import sys
from pathlib import Path


def _setup_frozen():
    base = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent
    models = base / "models"                    # the build script copies the voice model here
    if models.is_dir():
        os.environ.setdefault("HF_HUB_CACHE", str(models))
    # Not forced offline any more: voices download themselves the first time they are used.
    # Cached models (Kokoro) still work with no internet. Set VOCALIS_OFFLINE=1 to forbid all network use.
    if os.environ.get("VOCALIS_OFFLINE") == "1":
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
    if getattr(sys, "frozen", False) and sys.stdout is None:     # windowed exe has no console
        sys.stdout = sys.stderr = open(os.devnull, "w")


if __name__ == "__main__":
    multiprocessing.freeze_support()
    _setup_frozen()
    from vocalis.cli import main

    sys.exit(main(sys.argv[1:]))
