"""Builds dist/Vocalis/Vocalis.exe (run on Windows; PyInstaller cannot cross-compile).
Usage (inside the venv):  python build_exe.py [--console] [--no-models] [--keep-cache]
"""
import shutil
import sys
from pathlib import Path

import PyInstaller.__main__ as pyi

HERE = Path(__file__).parent
SEP = ";" if sys.platform.startswith("win") else ":"
console = "--console" in sys.argv          # keep a black window: shows errors while testing
with_models = "--no-models" not in sys.argv
keep_cache = "--keep-cache" in sys.argv     # skip PyInstaller's --clean: much faster second build


def have(mod: str) -> bool:
    import importlib.util
    return importlib.util.find_spec(mod) is not None


args = ["launcher.py", "--noconfirm", "--onedir", "--name", "Vocalis",
        "--add-data", f"vocalis/web{SEP}vocalis/web",
        "--collect-submodules", "uvicorn", "--collect-submodules", "vocalis",
        "--hidden-import", "multipart", "--hidden-import", "python_multipart",
        "--collect-data", "pyloudnorm", "--collect-binaries", "soundfile", "--collect-data", "soundfile"]
if not keep_cache:
    args += ["--clean"]
args += ["--console"] if console else ["--windowed"]
if sys.platform == "darwin":
    args += ["--osx-bundle-identifier", "app.vocalis.standalone"]
for mod in ("kokoro", "misaki", "espeakng_loader", "phonemizer", "language_tags", "num2words",
            "spacy", "en_core_web_sm", "webview", "lameenc", "argostranslate", "ctranslate2", "sentencepiece",
            "stanza", "minisbd", "sacremoses", "PIL", "pytesseract", "pypdfium2", "chatterbox", "snac"):
    if have(mod):
        args += ["--collect-all", mod]
        print("including", mod)
    else:
        print("NOT installed, skipped:", mod)
_icon = HERE / "assets" / ("vocalis.icns" if sys.platform == "darwin" else "vocalis.ico")
if sys.platform in ("win32", "darwin") and _icon.exists():
    args += ["--icon", str(_icon)]

pyi.run(args)
out = HERE / "dist" / "Vocalis"

if with_models:
    try:
        from huggingface_hub import constants
        src = Path(constants.HF_HUB_CACHE) / "models--hexgrad--Kokoro-82M"
        if src.is_dir():
            shutil.copytree(src, out / "models" / src.name, dirs_exist_ok=True)
            print("Copied the Kokoro voice model into the app folder (works offline).")
        else:
            print("Kokoro model not downloaded yet: run  python -m vocalis download-models  and build again.")
    except Exception as e:
        print("Could not copy the model:", e)

(out / "README.txt").write_text(
    "Vocalis\n=======\nDouble-click Vocalis.exe. Nothing you type or upload is saved.\n"
    "Keep this whole folder together (Vocalis.exe needs the files next to it).\n", encoding="utf-8")
print("\nBuilt:", out)
