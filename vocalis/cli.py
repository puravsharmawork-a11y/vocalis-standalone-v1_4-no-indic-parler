"""Command line: `python -m vocalis` opens the app window. Other commands for power users."""
import argparse
import sys
import threading
import time
import webbrowser
from pathlib import Path

from . import __version__


def cmd_serve(a):
    import uvicorn

    from .config import get_settings
    from .engines import get_registry
    from .server import create_app

    s = get_settings()
    port = a.port or s.port
    reg = get_registry()
    print(f"Vocalis {__version__}  -  engines: {', '.join(reg.engines) or 'none'}  -  {len(reg.voices)} voices")
    for n, why in reg.skipped.items():
        print(f"  (engine '{n}' skipped: {why})")
    if list(reg.engines) == ["mock"]:
        print("\n  WARNING: no speech engine is installed, so you will only hear test tones.")
        print("  Run the setup script again and answer Y to 'natural voices' (see README).\n")
    url = f"http://127.0.0.1:{port}"
    print(f"Open {url} in your browser. Press Ctrl+C (or click Quit in the window) to stop.")
    print("Nothing you type or upload is saved. Audio stays in memory and is deleted after "
          f"{s.retention_seconds // 60} minutes or when you click Clear.")
    if s.open_browser and not a.no_browser:
        threading.Timer(1.5, lambda: webbrowser.open(url)).start()
    uvicorn.run(create_app(), host=s.host, port=port, log_level="warning")


def cmd_app(a):
    from .desktop import run_window

    return run_window()


def cmd_voices(a):
    from .engines import get_registry

    for v in get_registry().voices.values():
        print(f"{v.key:32} {v.language:7} {v.gender:7} {v.label}")


def cmd_speak(a):
    from . import book, documents, options, pipeline, pronunciation

    if a.file:
        blocks = documents.extract_blocks(a.file, Path(a.file).read_bytes())
    else:
        blocks = documents.text_to_blocks(a.text if a.text else sys.stdin.read())
    form = dict(voice=a.voice, speed=a.speed, pitch=a.pitch, gain_db=a.gain, format=a.format, profile=a.profile,
                translate=a.translate, channels=a.channels, style=a.style, age=a.age, tone=a.tone, emotion=a.emotion,
                compress=a.compress, deess=a.deess, denoise=a.denoise, sentence_pause=a.sentence_pause,
                paragraph_pause=a.paragraph_pause, title_pause=a.title_pause)
    o = options.from_form(form)
    o.pronunciation = (Path(a.dictionary).read_text(encoding="utf-8") if a.dictionary else pronunciation.load()).splitlines()
    meta = book.Meta(title=a.title or "", author=a.author or "", narrator=a.narrator or "")
    spec = pipeline.make_spec(blocks, o, meta, a.audiobook)
    out = pipeline.run(spec, lambda p, msg: print(f"\r{p:3d}% {msg:46}", end="", flush=True))
    print()
    dest = Path(a.out or out.filename)
    dest.write_bytes(out.data)
    print(f"Saved {dest}  ({out.audio_seconds}s audio, {out.parts} file(s), made in {out.run_s}s)")
    for f in out.files:
        print(f"--- {f.name} ---\n{f.report.to_text()}")
    return 0 if out.passed else 2


def cmd_verify(a):
    from .standards import get_standard
    from .verifier import analyze

    rep = analyze(Path(a.path).read_bytes(), get_standard(a.profile))
    print(rep.to_text())
    return 0 if rep.passed else 2


def cmd_selftest(a):
    """Makes a short clip with the first available engine in EVERY export format and checks it.
    Safe to run any time. Also used by the build to prove the packaged app can write MP3, WAV, FLAC and OGG."""
    from . import documents, options, pipeline
    from .engines import get_registry

    reg = get_registry()
    voice = next((v for v in reg.voices.values() if v.language == "en-US"), None)
    if not voice:
        print("No English voice is available.")
        return 1
    print(f"Using voice {voice.key} ...")
    worst = 0
    for fmt in ("mp3", "wav", "flac", "ogg"):
        try:
            opts = options.from_form(dict(voice=voice.key, format=fmt, translate="off"))
            spec = pipeline.make_spec(documents.text_to_blocks("This is a short self test of the Vocalis audio pipeline."), opts, None, False)
            out = pipeline.run(spec)
            if fmt == "mp3":
                print(out.reports[0].to_text())
            if not out.data:
                raise RuntimeError("empty output")
            print(f"[{'PASS' if out.passed else 'WARN'}] {fmt.upper()} export: {len(out.data):,} bytes")
            if fmt == "mp3" and not out.passed:       # the other formats only need to be written without crashing
                worst = max(worst, 2)
        except Exception as e:                     # a missing codec/DLL in the packaged app shows up here
            print(f"[FAIL] {fmt.upper()} export crashed: {type(e).__name__}: {e}")
            worst = 1
    return worst


def cmd_languages(a):
    from . import languages
    from .engines import get_registry

    for r in languages.table(get_registry()):
        print(f"{r['code']:8} {r['name']:22} voice: {r['best_voice']:32} translator: {r['translator']}" + (f"   ({r['note']})" if r['note'] else ""))
    return 0


def cmd_bakeoff(a):
    from . import bakeoff

    path = bakeoff.run(a.lang, a.out, a.per_engine)
    print(f"Done. Open this file in a browser and let native speakers score it:\n  {path}")
    return 0


def cmd_download_translation(a):
    from . import translate

    if not translate.available() and not a.indictrans:
        print("Translation is not installed. Run setup again and choose translation, or: pip install -r requirements-translate.txt")
        return 1
    if a.indictrans:
        translate.download_indictrans()
        print("Done. IndicTrans2 will now be used for English <-> Indian-language translation.")
        return 0
    codes = [c.strip() for c in a.langs.split(",") if c.strip()]
    translate.download_pairs(codes)
    print("Done. English text can now be spoken in:", ", ".join(codes))
    return 0


def cmd_download_models(a):
    try:
        from huggingface_hub import snapshot_download
    except ImportError:
        print("Voice models are not installed. Run the setup script again and choose the 'natural voices' option.")
        return 1
    if getattr(a, "indian", False):
        print("Downloading the Indian voices: svara-TTS (about 7 GB) and its audio codec...")
        from .engines import svara
        for repo in (svara.MODEL, svara.SNAC_MODEL):
            print(" ->", repo)
            snapshot_download(repo)
        print("Done. Indian English and the Indian languages now work offline.")
        return 0
    print("Downloading the Kokoro voice model (about 350 MB, one time)...")
    snapshot_download("hexgrad/Kokoro-82M")
    print("Done. Vocalis can now work with no internet connection.")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="vocalis", description="Vocalis standalone text-to-speech")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("app", help="open the app in its own window (default)").set_defaults(fn=cmd_app)
    s = sub.add_parser("serve", help="open the app in your web browser")
    s.add_argument("--port", type=int)
    s.add_argument("--no-browser", action="store_true")
    s.set_defaults(fn=cmd_serve)
    sub.add_parser("voices", help="list voices").set_defaults(fn=cmd_voices)
    sp = sub.add_parser("speak", help="text/file -> audio file")
    sp.add_argument("--text"); sp.add_argument("--file"); sp.add_argument("--out")
    sp.add_argument("--voice", required=True, help="e.g. kokoro:af_heart (see `voices`)")
    sp.add_argument("--speed", type=float, default=1.0)
    sp.add_argument("--format", choices=["mp3", "wav", "flac", "ogg", "lpf"], default="mp3")
    sp.add_argument("--pitch", type=float, default=0.0, help="-4 to +4 semitones")
    sp.add_argument("--gain", type=float, default=0.0, help="-12 to +12 dB")
    sp.add_argument("--channels", choices=["mono", "stereo"], default="mono")
    sp.add_argument("--style", default="custom", help="custom | story | teaching | explaining")
    sp.add_argument("--age", default="adult", help="adult | kid | young | old")
    sp.add_argument("--tone", default="neutral", help="neutral | warm | formal | expressive")
    sp.add_argument("--emotion", default="neutral", help="neutral | calm | happy | serious | sad")
    sp.add_argument("--compress", default="off", help="off | light | medium | strong")
    sp.add_argument("--deess", default="off"); sp.add_argument("--denoise", default="off")
    sp.add_argument("--sentence-pause", dest="sentence_pause", type=float, default=0.35)
    sp.add_argument("--paragraph-pause", dest="paragraph_pause", type=float, default=0.8)
    sp.add_argument("--title-pause", dest="title_pause", type=float, default=1.5)
    sp.add_argument("--dictionary", help="pronunciation file (word => replacement per line)")
    sp.add_argument("--audiobook", action="store_true", help="split into chapter files with the standard names")
    sp.add_argument("--title"); sp.add_argument("--author"); sp.add_argument("--narrator")
    sp.add_argument("--profile", choices=["lead", "acx"], default="lead")
    sp.add_argument("--translate", default="auto", help="auto | off | source language code e.g. en")
    sp.set_defaults(fn=cmd_speak)
    v = sub.add_parser("verify", help="check an audio file against the standard")
    v.add_argument("path"); v.add_argument("--profile", choices=["lead", "acx"], default="lead")
    v.set_defaults(fn=cmd_verify)
    sub.add_parser("selftest", help="quick end-to-end check").set_defaults(fn=cmd_selftest)
    dm = sub.add_parser("download-models", help="pre-download voice models")
    dm.add_argument("--indian", action="store_true", help="download the Indian English / Indian-language voices (svara-TTS) instead")
    dm.set_defaults(fn=cmd_download_models)
    sub.add_parser("languages", help="which voice and translator is preferred for each language").set_defaults(fn=cmd_languages)
    bo = sub.add_parser("bakeoff", help="blind listening test of every installed voice for one language")
    bo.add_argument("--lang", default="hi-IN", help="language code, e.g. hi-IN")
    bo.add_argument("--out", default="bakeoff", help="folder to write the samples and index.html into")
    bo.add_argument("--per-engine", type=int, default=2, help="voices per engine (one female, one male)")
    bo.set_defaults(fn=cmd_bakeoff)
    dt = sub.add_parser("download-translation", help="install offline translation models (one time)")
    dt.add_argument("--langs", default="hi,bn", help="comma list from: hi,bn,ur,es,fr,de,it,pt")
    dt.add_argument("--indictrans", action="store_true", help="download the IndicTrans2 models instead (better Indian-language translation)")
    dt.set_defaults(fn=cmd_download_translation)
    a = p.parse_args(argv)
    if not a.cmd:
        a = p.parse_args(["app"])
    try:
        return a.fn(a) or 0
    except KeyboardInterrupt:
        return 0
    except Exception as e:
        print(f"\nError: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
