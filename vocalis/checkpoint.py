"""OPT-IN crash recovery for very long projects. When switched on, each finished chapter is saved to disk so a
power cut or crash can resume instead of starting over. This is the ONLY place audio touches the disk, it holds audio
and numbers (never the text), and the folder is deleted when the job finishes or when you press 'Delete saved progress'."""
import hashlib
import json
import shutil

from .config import get_settings


def _root():
    return get_settings().home / "checkpoints"


def job_key(*parts: str) -> str:
    return hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()[:20]


def track_key(job: str, name: str, content: str) -> str:
    return hashlib.sha256(f"{job}\x1f{name}\x1f{content}".encode("utf-8")).hexdigest()[:20]


def save(job: str, tkey: str, items: list[dict]) -> None:
    """items: [{name, seconds, report(dict), data(bytes)}]"""
    d = _root() / job
    d.mkdir(parents=True, exist_ok=True)
    meta = []
    for i, it in enumerate(items):
        (d / f"{tkey}.{i}.bin").write_bytes(it["data"])
        meta.append({"name": it["name"], "seconds": it["seconds"], "report": it["report"]})
    (d / f"{tkey}.json").write_text(json.dumps(meta), encoding="utf-8")


def load(job: str, tkey: str) -> list[dict] | None:
    d = _root() / job
    try:
        meta = json.loads((d / f"{tkey}.json").read_text(encoding="utf-8"))
        return [dict(m, data=(d / f"{tkey}.{i}.bin").read_bytes()) for i, m in enumerate(meta)]
    except (OSError, ValueError):
        return None


def clear(job: str | None = None) -> int:
    d = _root() / job if job else _root()
    n = sum(1 for _ in d.glob("*")) if d.exists() else 0
    shutil.rmtree(d, ignore_errors=True)
    return n
