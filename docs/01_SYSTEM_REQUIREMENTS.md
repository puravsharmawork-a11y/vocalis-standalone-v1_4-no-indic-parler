# 1. Vocalis: System requirements

Version 1.3.0 (16 Nov 2026).
**Every size and speed number below is an ESTIMATE. None was measured on a real Windows or Mac computer.**

## 1.1 Which computers can run it

| System | Status |
|---|---|
| Windows 10 / 11 (64-bit) | Target. The Windows scripts exist but have **not been run on a real PC yet** |
| macOS 12 or newer (Intel and Apple Silicon) | Target. Needs a separate build for each chip. **Not tested** |
| Linux 64-bit (most distributions) | The core was tested in a Linux sandbox, including a real PyInstaller build |
| Android, iPhone, iPad | **Not supported.** Would need the hosted web version (SaaS phase, parked) |

Two ways to get it running:

| Way | Python needed? | Internet needed? | Who it is for |
|---|---|---|---|
| **Finished app** (Setup.exe, .dmg, AppImage) | **No** | Only to download the app once | Normal users |
| **From the source folder** (`setup.bat` / `setup.sh`) | Yes, 3.11 or 3.12 | Yes, to download the parts | Developers and testers |

The finished app is made with `python build_exe.py` on each system (a Windows app must be built on Windows, and so on).
The build scripts for the installer, .dmg and AppImage are **drafts** (see doc 4).

## 1.2 Computer power

| | Minimum | Recommended |
|---|---|---|
| Memory (RAM) | 4 GB | 8 GB (16 GB for svara on CPU) |
| Processor | Any 64-bit, 4 cores | 8 cores |
| Graphics card | Not needed for Kokoro or eSpeak | NVIDIA GPU (Windows/Linux) for Chatterbox, svara |
| Screen | 1280 x 720 | any |

Speed with a normal CPU (estimate): Kokoro makes about 1 minute of audio per 1 minute. The first job is slower because the model loads.
Apple Silicon Macs run the heavy models on the CPU in this build (no GPU speed-up).

## 1.3 Disk space

| Part | Size (estimate) | Needed? |
|---|---|---|
| Program core | about 150 MB | Yes |
| Kokoro natural voices (model about 0.3 GB, plus PyTorch about 0.2 to 2 GB) | about 1.5 to 3 GB for the whole finished app | Recommended |
| Translation, each language pair (Argos) | about 100 MB | Optional |
| IndicTrans2 translation (two ~200M models) | about 1 to 2 GB | Optional |
| Tesseract program (reads scanned pages) | about 100 MB | Optional |
| Chatterbox (cloning, emotion) | several GB | Optional |
| svara-TTS (3.3B, Indian languages) | about 7 GB on a GPU; about 13 GB of RAM on a CPU | Optional |
| Working space while running | **none on disk**: audio is held in memory and deleted after 15 minutes | n/a |

Size of one finished audio file (calculated): 60 minutes of MP3 at 192 kbps is about **86 MB**. 60 minutes of WAV (44.1 kHz, mono, 16-bit) is about **318 MB**.
A 60-minute file is also held in memory while it is made.

## 1.4 Internet

| When | Why |
|---|---|
| Setup | Download the program parts and the voice / translation models |
| Normal use | **Not needed** for local voices (Kokoro, eSpeak, Chatterbox, svara) and offline translation |
| Azure voices (optional, paid) | **Text is sent to Microsoft.** This breaks the "store nothing" promise, so it is switched off unless you add a key |

## 1.5 Software parts (dependencies)

| File | Contains | Required? |
|---|---|---|
| `requirements.txt` | FastAPI, uvicorn, numpy, scipy, soundfile, pyloudnorm, lameenc, pywebview, python-docx, pypdf, pillow, num2words | **Yes (core)** |
| `requirements-voices.txt` | kokoro, misaki[en], huggingface_hub (brings PyTorch) | Natural voices |
| `requirements-translate.txt` | argostranslate | Translation |
| `requirements-indic.txt` | torch, transformers, snac, IndicTransToolkit, sentencepiece | svara voices and IndicTrans2 |
| `requirements-ocr.txt` | pytesseract, pypdfium2 (also install the Tesseract program) | Scanned PDFs and images |
| `requirements-cloning.txt` | chatterbox-tts | Voice cloning |
| `requirements-dev.txt` | pytest, httpx | Developers only |
| (system) eSpeak NG | Robotic fallback voice for about 29 languages | Recommended on Linux (`apt install espeak-ng libsndfile1`) |
| (system) Tesseract | OCR engine | Only for scanned documents |
| (system) Python 3.11 or 3.12 | Runs the program | Only when running from source |

## 1.6 Settings you can change (environment variables)

| Name | Default | Meaning |
|---|---|---|
| `VOCALIS_PORT` | 8765 | Local port (the app only listens on 127.0.0.1) |
| `VOCALIS_RETENTION_SECONDS` | 900 | How long finished audio stays in memory (15 min) |
| `VOCALIS_MAX_CHARS` | 2000000 | Longest text accepted |
| `VOCALIS_MAX_UPLOAD_MB` | 25 | Largest uploaded file |
| `VOCALIS_WORKERS` | 1 | Jobs at the same time |
| `VOCALIS_ENGINES` | auto | Force engines, e.g. `kokoro,espeak` |
| `VOCALIS_METADATA` | on | Write the privacy-safe usage log (`off` to stop it) |
| `VOCALIS_HOME_DIR` | `~/.vocalis` | Where the log, pronunciation lists and saved voices go |
| `VOCALIS_OPEN_BROWSER` | on | Open the browser if the app window cannot open |
