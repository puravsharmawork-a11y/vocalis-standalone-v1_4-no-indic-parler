"""Voice packs: optional models the user downloads from inside the app, one pack at a time.

Why: the big models (Indian voices, translation) are not inside the installer. Each user picks only what they need
(for example just Hindi translation, or just the Indian voices), sees the size first, and gets progress and plain messages.

Rules kept here:
* Nothing the user types is ever sent anywhere. A download only contacts huggingface.co (or the Argos package server).
* One download at a time. A cancelled or interrupted download resumes where it stopped.
* A pack counts as installed only when ALL its files finished (a ".partial" flag is kept while it runs).
* Flag files live inside the model cache folder, never in the Vocalis home folder.
"""
import fnmatch
import importlib.util
import os
import re
import shutil
import threading
import time
from dataclasses import dataclass
from pathlib import Path


class PackError(Exception):
    """Message is safe to show to the user."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


class _Cancelled(Exception):
    pass


@dataclass(frozen=True)
class Repo:
    id: str
    allow: tuple = ()          # only these file patterns; () = the whole repository


@dataclass(frozen=True)
class Pack:
    id: str
    kind: str                  # "voice" | "translation"
    title: str
    summary: str
    languages: tuple           # base language codes, e.g. ("hi", "ta")
    size_label: str            # honest, approximate; the exact size is shown once the download starts
    size_mb: int               # rough number, only used for the disk-space warning before the exact size is known
    repos: tuple = ()
    needs: tuple = ()          # python modules this build must contain
    engine: str = ""           # engine that becomes usable
    argos: str = ""            # language code, for Argos translation packs
    note: str = ""
    hint: str = ""             # developer hint when the build lacks the program parts


# ---------------------------------------------------------------- catalogue

def catalog() -> dict:
    """Built lazily so that importing this module never imports the heavy engines."""
    from . import translate as tr
    from .engines import svara

    names = tr.NAMES
    out: dict[str, Pack] = {}

    def add(p: Pack):
        out[p.id] = p

    add(Pack("kokoro", "voice", "Natural voices (Kokoro)",
             "Small, fast and good on any computer. Best for English; also Hindi, Spanish, French, Italian and Portuguese.",
             ("en", "hi", "es", "fr", "it", "pt"), "about 350 MB", 350,
             repos=(Repo("hexgrad/Kokoro-82M"),), needs=("kokoro",), engine="kokoro",
             note="Works on a normal CPU. Hindi quality is average, so listen first.",
             hint="pip install -r requirements-voices.txt"))
    add(Pack("svara", "voice", "Indian voices with emotions (svara-TTS)",
             "19 Indian languages with emotion tags. One big model for all of them.",
             tuple(sorted(svara.LANGS)), "about 7 GB", 7000,
             repos=(Repo(svara.MODEL), Repo(svara.SNAC_MODEL)), needs=("torch", "transformers", "snac"), engine="svara",
             note="Needs a good NVIDIA GPU to be comfortable. Judge the sound by listening.",
             hint="pip install -r requirements-indic.txt"))
    add(Pack("indictrans2", "translation", "Indian-language translation (IndicTrans2)",
             "Translates English to and from 17 Indian languages, so English text can be spoken in them. Better than the small packs below.",
             tuple(sorted(c for c in tr.INDIC_T2 if c != "en")), "about 1 to 2 GB", 1500,
             repos=tuple(Repo(m) for m in tr.IT2_MODELS.values()), needs=("transformers", "torch"),
             note="The Indic-to-English part may ask for terms to be accepted on huggingface.co.",
             hint="pip install -r requirements-indic.txt"))
    for code in sorted(c for c in tr.SUPPORTED if c != "en"):
        nm = names.get(code, code)
        add(Pack(f"translate-{code}", "translation", f"Translation: English and {nm}",
                 f"Lets English text be spoken in {nm} (and {nm} text be read in English). Small, runs offline.",
                 (code,), "roughly 100 to 300 MB", 200, needs=("argostranslate",), argos=code,
                 note="No exact progress bar for this one; it can take a few minutes.",
                 hint="pip install -r requirements-translate.txt"))
    return out


def get_pack(pid: str) -> Pack:
    p = catalog().get(pid)
    if p is None:
        raise PackError("Unknown pack.", 404)
    return p


# ---------------------------------------------------------------- where files live

def cache_root() -> Path:
    for var in ("HF_HUB_CACHE", "HUGGINGFACE_HUB_CACHE"):      # read at call time: the launcher sets it before anything imports
        if os.environ.get(var):
            return Path(os.environ[var])
    if os.environ.get("HF_HOME"):
        return Path(os.environ["HF_HOME"]) / "hub"
    try:
        from huggingface_hub import constants
        return Path(constants.HF_HUB_CACHE)
    except Exception:
        base = Path(os.environ.get("XDG_CACHE_HOME") or (Path.home() / ".cache"))
        return base / "huggingface" / "hub"


def repo_dir(repo_id: str) -> Path:
    return cache_root() / ("models--" + repo_id.replace("/", "--"))


def _flag(pid: str) -> Path:
    return cache_root() / f".vocalis-{pid}.partial"


def _repo_present(repo_id: str) -> bool:
    if os.path.isdir(repo_id):                       # a model folder on this computer, not a Hugging Face name
        return True
    d = repo_dir(repo_id)
    snaps = d / "snapshots"
    if not snaps.is_dir():
        return False
    if (d / "blobs").is_dir() and any(d.glob("blobs/*.incomplete")):
        return False
    return any(f.exists() for f in snaps.glob("*/*"))


def _have_modules(mods) -> bool:
    return all(importlib.util.find_spec(m) is not None for m in mods)


_argos_cache: dict = {}


def _argos_has(code: str) -> bool:
    """Cached for a few seconds: the screen polls while a download runs, and asking Argos each time is slow."""
    hit = _argos_cache.get(code)
    if hit and time.time() - hit[0] < 20:
        return hit[1]
    val = _argos_has_uncached(code)
    _argos_cache[code] = (time.time(), val)
    return val


def _argos_has_uncached(code: str) -> bool:
    try:
        import argostranslate.translate as at
        langs = {l.code: l for l in at.get_installed_languages()}
        has = lambda a, b: a in langs and any(t.to_lang.code == b for t in langs[a].translations_from)
        return has("en", code) and has(code, "en")
    except Exception:
        return False


def is_installed(p: Pack) -> bool:
    if p.argos:
        return _argos_has(p.argos)
    return not _flag(p.id).exists() and all(_repo_present(r.id) for r in p.repos)


def is_available(p: Pack) -> bool:
    return _have_modules(p.needs + (() if p.argos else ("huggingface_hub",)))


def free_bytes() -> int:
    d = cache_root()
    while not d.exists() and d != d.parent:
        d = d.parent
    return shutil.disk_usage(d).free


def used_bytes(p: Pack) -> int:
    total = 0
    for r in p.repos:
        for f in repo_dir(r.id).rglob("*"):
            try:
                if f.is_file() and not f.is_symlink():
                    total += f.stat().st_size
            except OSError:
                pass
    return total


def engine_pack_missing(engine: str) -> str | None:
    """Pack id when this engine's model is not downloaded yet, else None. Engines without a pack are always fine."""
    for p in catalog().values():
        if p.engine == engine:
            return None if is_installed(p) else p.id
    return None


# ---------------------------------------------------------------- friendly errors

def friendly(e: Exception) -> str:
    text = f"{type(e).__name__} {e}".lower()
    if isinstance(e, PackError):
        return str(e)
    if "no space left" in text or getattr(e, "errno", None) == 28:
        return "Not enough free disk space for this pack. Free some space and press Download again; it continues where it stopped."
    if "gated" in text or re.search(r"\b40[13]\b", text):
        return ("This model needs a Hugging Face login, which this app cannot do. Please tell the developer: the model must be "
                "copied to a public repository.")
    if re.search(r"\b404\b", text) or "repository not found" in text or "entry not found" in text:
        return "The model files were not found online. The model may have moved. Please tell the developer."
    if any(w in text for w in ("connection", "connect", "timeout", "timed out", "max retries", "resolve", "network",
                               "offline", "unreachable", "name or service")):
        return "No internet connection (or huggingface.co cannot be reached). Connect and press Download again; it continues where it stopped."
    return f"The download stopped: {str(e)[:250]}"


# ---------------------------------------------------------------- the downloader

def _default_list_files(repo_id: str):
    from huggingface_hub import HfApi
    info = HfApi().model_info(repo_id, files_metadata=True)
    return [(s.rfilename, int(s.size or 0)) for s in (info.siblings or [])]


def _default_snapshot(repo_id: str, allow, tqdm_class):
    from huggingface_hub import snapshot_download
    return snapshot_download(repo_id, allow_patterns=list(allow) or None, tqdm_class=tqdm_class)


def _default_argos(code: str):
    from . import translate as tr
    for a, b in (("en", code), (code, "en")):
        tr._ensure_pair(a, b)


class Job:
    def __init__(self, pack: Pack):
        self.pack = pack
        self.state = "downloading"          # downloading | done | error | cancelled
        self.done = 0
        self.total = 0
        self.message = "Starting..."
        self.indeterminate = False
        self.started = time.time()
        self.cancel = threading.Event()
        self._lock = threading.Lock()

    def add(self, n: int):
        with self._lock:
            self.done += int(n)

    def view(self) -> dict:
        return {"state": self.state, "done": self.done, "total": self.total, "message": self.message,
                "indeterminate": self.indeterminate, "seconds": int(time.time() - self.started)}


class Manager:
    def __init__(self, list_files=None, snapshot=None, argos=None, background=True):
        self._list_files = list_files or _default_list_files
        self._snapshot = snapshot or _default_snapshot
        self._argos = argos or _default_argos
        self._background = background
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()

    # -- queries
    def active(self) -> Job | None:
        return next((j for j in self._jobs.values() if j.state == "downloading"), None)

    def describe(self, p: Pack) -> dict:
        job = self._jobs.get(p.id)
        installed = is_installed(p)
        available = is_available(p)
        if job and job.state == "downloading":
            state = "downloading"
        elif installed:
            state = "installed"
        elif not available:
            state = "unavailable"
        elif job and job.state == "error":
            state = "error"
        else:
            state = "missing"
        names = _names()
        d = {"id": p.id, "kind": p.kind, "title": p.title, "summary": p.summary, "note": p.note,
             "languages": [{"code": c, "name": names.get(c, c)} for c in p.languages],
             "size_label": p.size_label, "state": state, "installed": installed, "available": available,
             "removable": not p.argos and installed, "engine": p.engine,
             "message": job.message if job and state in ("downloading", "error") else "",
             "progress": job.view() if job and state == "downloading" else None}
        if state == "unavailable":
            d["message"] = "This copy of Vocalis does not include the program parts this pack needs, so it cannot be used here."
            d["hint"] = p.hint
        if state == "installed" and not p.argos:
            d["used_mb"] = round(used_bytes(p) / 1e6)
        if job and job.state == "cancelled" and state == "missing":
            d["message"] = "Download paused. Press Download to continue where it stopped."
        return d

    def overview(self) -> dict:
        act = self.active()
        return {"packs": [self.describe(p) for p in catalog().values()], "busy": act.pack.id if act else None,
                "cache_dir": str(cache_root()), "free_gb": round(free_bytes() / 1e9, 1),
                "languages": _language_list()}

    # -- actions
    def start(self, pid: str) -> None:
        p = get_pack(pid)
        with self._lock:
            act = self.active()
            if act:
                raise PackError(f"Another download is running ({act.pack.title}). Wait for it to finish or cancel it first.", 409)
            if not is_available(p):
                raise PackError("This copy of Vocalis does not include the program parts this pack needs.", 409)
            if is_installed(p):
                raise PackError("This pack is already downloaded.", 409)
            job = Job(p)
            self._jobs[pid] = job
        if self._background:
            threading.Thread(target=self._run, args=(p, job), daemon=True, name=f"pack-{pid}").start()
        else:
            self._run(p, job)

    def cancel(self, pid: str) -> None:
        job = self._jobs.get(pid)
        if not job or job.state != "downloading":
            raise PackError("Nothing is downloading for this pack.", 409)
        job.cancel.set()
        job.message = "Cancelling..."

    def remove(self, pid: str) -> None:
        p = get_pack(pid)
        if p.argos:
            raise PackError("Small translation packs cannot be removed from here.", 409)
        act = self.active()
        if act and act.pack.id == pid:
            raise PackError("Cancel the download first.", 409)
        root = cache_root().resolve()
        for r in p.repos:
            d = repo_dir(r.id).resolve()
            if d.parent != root:                         # never delete outside the model folder
                raise PackError("Unexpected model folder; nothing was deleted.", 500)
            shutil.rmtree(d, ignore_errors=True)
        _flag(pid).unlink(missing_ok=True)
        self._jobs.pop(pid, None)

    # -- worker
    def _run(self, p: Pack, job: Job) -> None:
        try:
            if p.argos:
                job.indeterminate = True
                job.message = "Downloading the translation models (this can take a few minutes)..."
                self._argos(p.argos)
                _argos_cache.clear()
            else:
                self._download_repos(p, job)
            job.state, job.message = "done", "Ready."
        except _Cancelled:
            job.state, job.message = "cancelled", "Download paused."
        except Exception as e:                                # message is shown to the user
            if job.cancel.is_set():
                job.state, job.message = "cancelled", "Download paused."
            else:
                job.state, job.message = "error", friendly(e)

    def _download_repos(self, p: Pack, job: Job) -> None:
        job.message = "Checking the size..."
        total = 0
        for r in p.repos:
            if os.path.isdir(r.id):
                continue
            for name, size in self._list_files(r.id):
                if not r.allow or any(fnmatch.fnmatch(name, pat) for pat in r.allow):
                    total += size
        job.total = total
        need = total or p.size_mb * 1_000_000
        if free_bytes() < need * 1.05:
            raise PackError(f"Not enough free disk space: this pack needs about {need / 1e9:.1f} GB and {free_bytes() / 1e9:.1f} GB is free "
                            f"in {cache_root()}.")
        flag = _flag(p.id)
        flag.parent.mkdir(parents=True, exist_ok=True)
        flag.write_text(str(int(time.time())), encoding="utf-8")
        cls = _progress_class(job)
        for r in p.repos:
            if job.cancel.is_set():
                raise _Cancelled()
            if os.path.isdir(r.id):
                continue
            job.message = f"Downloading {r.id} ..."
            self._snapshot(r.id, r.allow, cls)
        flag.unlink(missing_ok=True)


def _progress_class(job: Job):
    """A tqdm replacement that counts bytes into the job instead of drawing a bar, and stops on cancel."""
    from tqdm.auto import tqdm

    class _P(tqdm):
        def __init__(self, *a, **kw):
            kw.pop("name", None)
            self._bytes = kw.get("unit") == "B"
            initial = kw.get("initial") or 0
            kw["disable"] = True
            super().__init__(*a, **kw)
            if self._bytes and initial:
                job.add(initial)

        def update(self, n=1):
            if job.cancel.is_set():
                raise _Cancelled()
            if self._bytes and n:
                job.add(n)
            return True

    return _P


def _names() -> dict:
    from . import translate as tr
    return tr.NAMES


def _language_list() -> list:
    names = _names()
    codes = sorted({c for p in catalog().values() for c in p.languages}, key=lambda c: names.get(c, c))
    return [{"code": c, "name": names.get(c, c)} for c in codes]


_manager: Manager | None = None


def get_manager() -> Manager:
    global _manager
    if _manager is None:
        _manager = Manager()
    return _manager
