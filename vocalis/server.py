"""Local web server (127.0.0.1 only). Serves the window you see and a small JSON API."""
import io
import os
import threading
import time
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, Response

from . import __version__, packs, book, checkpoint, cover, dialogue, documents, languages, normalize, ocr, options as opt, pipeline, pronunciation, verifier
from . import translate as tr
from .config import get_settings
from .engines import get_registry
from .jobs import JobManager
from .standards import PROFILES, get_standard
from .textproc import detect_language

WEB = Path(__file__).parent / "web"
LOCAL_HOSTS = ("127.0.0.1", "localhost", "testserver")


def create_app() -> FastAPI:
    app = FastAPI(title="Vocalis", version=__version__, docs_url=None, redoc_url=None, openapi_url=None)
    jobs = JobManager()
    s = get_settings()

    @app.middleware("http")
    async def local_only(request: Request, call_next):
        """Blocks other websites from talking to this local server (DNS-rebinding / cross-site posts)."""
        host = (request.headers.get("host") or "").split(":")[0]
        if host not in LOCAL_HOSTS:
            return JSONResponse({"detail": "Local access only."}, status_code=403)
        origin = request.headers.get("origin")
        if origin and origin.split("://")[-1].split(":")[0] not in LOCAL_HOSTS:
            return JSONResponse({"detail": "Cross-site requests are blocked."}, status_code=403)
        resp = await call_next(request)
        resp.headers["Cache-Control"] = "no-store"
        resp.headers["X-Content-Type-Options"] = "nosniff"
        return resp

    @app.get("/", response_class=HTMLResponse)
    def index():
        return (WEB / "index.html").read_text(encoding="utf-8")

    @app.get("/api/info")
    def info():
        d = get_registry().info()
        d.update(version=__version__, retention_seconds=s.retention_seconds, max_chars=s.max_chars,
                 max_upload_mb=s.max_upload_mb, formats=list(opt.FORMATS), metadata_logging=s.metadata,
                 limits=opt.LIMITS, styles=list(opt.STYLES), ages=list(opt.AGES), tones=list(opt.TONES),
                 emotions=[e for e in opt.EMOTIONS if e != "neutral"], ocr_available=ocr.available(),
                 cloud=any(v.cloud for v in get_registry().voices.values()),
                 best_voices={r["code"]: r["best_voice"] for r in languages.table(get_registry())},
                 cloning_available="chatterbox" in get_registry().engines, dictionaries=pronunciation.names(),
                 translation={"available": tr.available(), "supported": sorted(tr.SUPPORTED), "non_latin": sorted(tr.NON_LATIN)},
                 profiles=[{"name": p.name, "label": p.label} for p in PROFILES.values()])
        return d

    def _require_packs(*voice_keys):
        """Stops early, with a plain message, when a chosen voice's model has not been downloaded yet."""
        reg = get_registry()
        for key in {k for k in voice_keys if k}:
            engine = str(key).split(":")[0]
            pid = packs.engine_pack_missing(engine) if engine in reg.engines else None
            if pid:
                p = packs.get_pack(pid)
                raise HTTPException(400, f"This voice needs the pack \"{p.title}\" ({p.size_label}). Open the Voice packs tab, "
                                         "download it once, then try again.")

    @app.get("/api/packs")
    def packs_overview():
        return packs.get_manager().overview()

    @app.post("/api/packs/{pid}/download")
    def packs_download(pid: str):
        try:
            packs.get_manager().start(pid)
        except packs.PackError as e:
            raise HTTPException(e.status, str(e))
        return {"started": pid}

    @app.post("/api/packs/{pid}/cancel")
    def packs_cancel(pid: str):
        try:
            packs.get_manager().cancel(pid)
        except packs.PackError as e:
            raise HTTPException(e.status, str(e))
        return {"cancelling": pid}

    @app.delete("/api/packs/{pid}")
    def packs_remove(pid: str):
        try:
            packs.get_manager().remove(pid)
        except packs.PackError as e:
            raise HTTPException(e.status, str(e))
        return {"removed": pid}

    @app.post("/api/detect")
    def detect(text: str = Form("")):
        return {"language": detect_language(text)}

    @app.get("/api/dictionaries")
    def list_dictionaries():
        return {"names": pronunciation.names()}

    @app.get("/api/pronunciation")
    def get_dictionary(name: str = "default"):
        return {"name": pronunciation.safe(name), "text": pronunciation.load(name)}

    @app.put("/api/pronunciation")
    def put_dictionary(text: str = Form(""), name: str = Form("default")):
        return {"saved": pronunciation.save(text, name), "rules": len(pronunciation.parse(text)), "name": pronunciation.safe(name)}

    @app.delete("/api/pronunciation")
    def del_dictionary(name: str):
        return {"deleted": pronunciation.delete(name)}

    async def _read_input(text: str, file: UploadFile | None, line_mode: bool = False, ocr_lang: str = "eng"):
        """-> (blocks, input_type)"""
        if file is not None and file.filename:
            data = await file.read(s.max_upload_mb * 1024 * 1024 + 1)
            if len(data) > s.max_upload_mb * 1024 * 1024:
                raise HTTPException(400, f"That file is bigger than {s.max_upload_mb} MB.")
            try:
                blocks = documents.extract_blocks(file.filename, data, line_mode=line_mode, ocr_lang=ocr_lang)
            except documents.ExtractError as e:
                raise HTTPException(400, str(e))
            return blocks, documents.file_kind(file.filename)
        return documents.text_to_blocks(text, line_mode=line_mode), "typed"

    def _ocr_lang(form: dict) -> str:
        if form.get("ocr_lang"):
            return str(form["ocr_lang"])
        voice = get_registry().voices.get(str(form.get("voice", "")))
        return ocr.OCR_LANG.get(voice.language.split("-")[0], "eng") if voice else "eng"

    async def _cover_bytes(cover_file):
        if cover_file is not None and cover_file.filename:
            data = await cover_file.read(12 * 1024 * 1024)
            try:
                if not cover.validate(data)["metrics"]["format"] in ("JPEG", "PNG"):
                    raise ValueError
            except ValueError:
                raise HTTPException(400, "The cover must be a readable JPEG or PNG image.")
            return data
        return None

    def _options(form: dict) -> opt.Options:
        o = opt.from_form(form)
        rules_text = form.get("pronunciation")
        o.pronunciation = (rules_text if rules_text is not None else pronunciation.load()).splitlines()
        return o

    @app.post("/api/jobs")
    async def create_job(request: Request, file: UploadFile | None = File(None), cover_file: UploadFile | None = File(None)):
        form = dict((await request.form()).items())
        form.pop("file", None)
        cover_up = form.pop("cover", None) or cover_file
        try:
            o = _options(form)
        except ValueError as e:
            raise HTTPException(400, str(e))
        _require_packs(o.voice, getattr(o, "quote_voice", ""))
        blocks, input_type = await _read_input(str(form.get("text", "")), file, line_mode=o.dialogue, ocr_lang=_ocr_lang(form))
        chars = sum(len(b.text) for b in blocks)
        if chars > s.max_chars:
            raise HTTPException(400, f"That is {chars:,} characters; the limit is {s.max_chars:,}. Split it into parts or raise VOCALIS_MAX_CHARS.")
        audiobook = str(form.get("audiobook", "")).lower() in ("1", "true", "on", "yes")
        yes = lambda k, d="1": str(form.get(k, d)).lower() in ("1", "true", "on", "yes")
        meta = book.Meta(title=str(form.get("book_title", "")).strip(), author=str(form.get("book_author", "")).strip(),
                         narrator=str(form.get("book_narrator", "")).strip(), publisher=str(form.get("book_publisher", "")).strip(),
                         year=str(form.get("book_year", "")).strip(), opening_text=str(form.get("opening_text", "")),
                         closing_text=str(form.get("closing_text", "")), include_preview=yes("include_preview"),
                         include_credits=yes("include_credits"), include_toc=yes("include_toc"),
                         preview_words=int(float(form.get("preview_words") or 150)))
        cover_data = await _cover_bytes(cover_up) if hasattr(cover_up, "read") else None
        try:
            spec = pipeline.make_spec(blocks, o, meta, audiobook, cover=cover_data)
        except (ValueError, tr.TranslateError) as e:
            raise HTTPException(400, str(e))
        return {"job_id": jobs.submit(spec, input_type, chars)}

    @app.post("/api/speakers")
    async def detect_speakers(request: Request, file: UploadFile | None = File(None)):
        form = dict((await request.form()).items())
        form.pop("file", None)
        blocks, _ = await _read_input(str(form.get("text", "")), file, line_mode=True)
        _, found = dialogue.parse(blocks)
        return {"speakers": [{"name": n, "lines": c} for n, c in found.items()]}

    @app.post("/api/scan")
    async def scan(request: Request, file: UploadFile | None = File(None)):
        """Pronunciation intelligence: the terms a voice is likely to get wrong, with suggested spoken forms."""
        form = dict((await request.form()).items())
        form.pop("file", None)
        blocks, _ = await _read_input(str(form.get("text", "")), file, ocr_lang=_ocr_lang(form))
        voice = get_registry().voices.get(str(form.get("voice", "")))
        text = "\n".join(b.text for b in blocks)[:400_000]
        return {"items": normalize.scan(text, voice.language if voice else "en-US")}

    @app.post("/api/voices/clone")
    async def clone_voice(file: UploadFile = File(...), name: str = Form(...), language: str = Form("en-US"),
                          gender: str = Form("female"), consent: str = Form(""), brand: str = Form("")):
        """Save a voice profile from a short recording. Needs the Chatterbox engine and the speaker's consent."""
        import json as _json
        import secrets
        import time as _t

        import numpy as np
        import soundfile as sf
        reg = get_registry()
        if "chatterbox" not in reg.engines:
            raise HTTPException(400, "Voice cloning needs the Chatterbox engine. See the README, section Voice cloning.")
        if consent.lower() not in ("1", "true", "on", "yes"):
            raise HTTPException(400, "Please confirm that you own this voice or have the speaker's permission.")
        label = "".join(ch for ch in name if ch.isprintable()).strip()[:40]
        if not label:
            raise HTTPException(400, "Give the voice a name.")
        raw = await file.read(40 * 1024 * 1024)
        try:
            x, sr = sf.read(io.BytesIO(raw), dtype="float32", always_2d=True)
        except Exception:
            raise HTTPException(400, "That recording could not be read (use WAV, MP3, FLAC or OGG).")
        mono = x.mean(axis=1)
        dur = len(mono) / sr
        if dur < 5 or dur > 120:
            raise HTTPException(400, f"The recording is {dur:.0f} seconds. Use a clean recording of 5 to 120 seconds (10-30 s is ideal).")
        if float(np.sqrt(np.mean(mono ** 2))) < 0.003:
            raise HTTPException(400, "The recording is almost silent.")
        vid = secrets.token_hex(5)
        from .engines.chatterbox import voices_dir
        voices_dir().mkdir(parents=True, exist_ok=True)
        sf.write(str(voices_dir() / f"{vid}.wav"), mono, sr, subtype="PCM_16")
        try:
            brand_cfg = _json.loads(brand) if brand else {}
        except ValueError:
            brand_cfg = {}
        (voices_dir() / f"{vid}.json").write_text(_json.dumps({
            "id": vid, "name": label, "language": language, "gender": gender, "brand": brand_cfg,
            "consent": "Speaker's permission confirmed by the user", "created": int(_t.time())}), encoding="utf-8")
        reg.refresh()
        return {"voice": f"chatterbox:clone_{vid}", "name": label}

    @app.delete("/api/voices/{vid}")
    def delete_voice(vid: str):
        from .engines.chatterbox import voices_dir
        vid = "".join(c for c in vid if c.isalnum())
        for ext in ("wav", "json"):
            try:
                (voices_dir() / f"{vid}.{ext}").unlink()
            except OSError:
                pass
        get_registry().refresh()
        return {"deleted": True}

    @app.delete("/api/checkpoints")
    def delete_checkpoints():
        return {"deleted": checkpoint.clear()}

    @app.post("/api/preview")
    async def preview(request: Request, file: UploadFile | None = File(None)):
        """Short sample with the current settings, returned directly (nothing is stored)."""
        form = dict((await request.form()).items())
        form.pop("file", None)
        form["format"] = "mp3"
        try:
            o = _options(form)
            reg = get_registry()
            if o.voice not in reg.voices:
                raise ValueError("Please choose a voice from the list.")
            voice = reg.voice(o.voice)
            _require_packs(o.voice)
            text = str(form.get("text", "")).strip()
            if file is not None and file.filename:
                blocks, _ = await _read_input("", file, ocr_lang=_ocr_lang(form))
                text = " ".join(b.text for b in blocks[:5])
            use_sample = not text
            if use_sample:
                text = dict((v["key"], v["sample"]) for v in reg.info()["voices"]).get(o.voice, "")
                if not text:
                    raise ValueError("Type some text to preview this voice.")
            if len(text) > 220:
                cut = text[:220]
                text = cut[:max(cut.rfind(". "), cut.rfind("। "), 120) + 1] if (". " in cut or "। " in cut) else cut
            spec = pipeline.make_spec(documents.text_to_blocks(text), o, None, False, preview=True,
                                      apply_translation=not use_sample)
            out = pipeline.run(spec)
        except (ValueError, tr.TranslateError) as e:
            raise HTTPException(400, str(e))
        return Response(out.data, media_type="audio/mpeg", headers={"Cache-Control": "no-store"})

    @app.get("/api/jobs/{job_id}")
    def job_status(job_id: str):
        j = jobs.get(job_id)
        if not j:
            raise HTTPException(404, "That audio has expired or was cleared. Please generate it again.")
        d = {"status": j.status, "progress": j.progress, "stage": j.stage, "error": j.error}
        if j.output:
            o = j.output
            d.update(filename=o.filename, seconds=o.audio_seconds, parts=o.parts, passed=o.passed, size=len(o.data),
                     notes=o.notes, extras=o.extras, expires_in=max(0, int(j.expires - time.time())),
                     files=[{"name": f.name, "seconds": round(f.seconds, 1), **f.report.to_dict()} for f in o.files],
                     reports=[f.report.to_dict() for f in o.files])
        return d

    @app.get("/api/jobs/{job_id}/audio")
    def job_audio(job_id: str, download: int = 0, index: int = -1):
        j = jobs.get(job_id)
        if not j or not j.output:
            raise HTTPException(404, "That audio has expired or was cleared. Please generate it again.")
        o = j.output
        if index >= 0:                                    # listen to one file of a multi-file result
            if index >= len(o.files):
                raise HTTPException(404, "No such file.")
            f = o.files[index]
            ext = j.output.filename.rsplit(".", 1)[-1] if not o.filename.endswith((".zip", ".lpf")) else _ext_of(f.data)
            return Response(f.data, media_type={"mp3": "audio/mpeg", "wav": "audio/wav", "flac": "audio/flac", "ogg": "audio/ogg"}.get(ext, "audio/mpeg"),
                            headers={"Content-Disposition": "inline"})
        headers = {"Content-Disposition": f'{"attachment" if download else "inline"}; filename="{o.filename}"'}
        return Response(o.data, media_type=o.content_type, headers=headers)

    @app.delete("/api/jobs/{job_id}")
    def clear(job_id: str):
        jobs.clear(job_id)
        return {"cleared": True}

    @app.post("/api/verify")
    async def verify(file: UploadFile = File(...), profile: str = Form("lead")):
        data = await file.read(300 * 1024 * 1024)
        try:
            return verifier.analyze(data, get_standard(profile)).to_dict()
        except ValueError as e:
            raise HTTPException(400, str(e))

    @app.post("/api/cover")
    async def check_cover(file: UploadFile = File(...)):
        data = await file.read(40 * 1024 * 1024)
        try:
            return cover.validate(data)
        except ValueError as e:
            raise HTTPException(400, str(e))

    @app.post("/api/quit")
    def quit_app():
        jobs.clear_all()
        threading.Timer(0.4, lambda: os._exit(0)).start()
        return {"bye": True}

    return app


def _ext_of(data: bytes) -> str:
    if data[:4] == b"RIFF":
        return "wav"
    if data[:4] == b"fLaC":
        return "flac"
    if data[:4] == b"OggS":
        return "ogg"
    return "mp3"
