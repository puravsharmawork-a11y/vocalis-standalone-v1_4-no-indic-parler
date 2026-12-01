# 4. Vocalis: Developer handoff

Version 1.3.0, 16 Nov 2026. Owner: Vedansh. Built for a lead; planning documents by @purav (9 to 10 Nov 2026).
Read this first, then `CONTEXT.md` (the short version to paste into an AI), then the code.

## 4.1 What this is, in one paragraph

A local text-to-speech tool that turns text or files into audio meeting an audio standard (loudness, peak, noise floor, silences, file length).
It runs on the user's computer, opens in its own window (pywebview, browser as fallback), and **stores no user content**.
It replaced an earlier SaaS demo (FastAPI + Redis/RQ + Postgres + S3 + Razorpay + Next.js, never run on a real machine); accounts, billing, queue and storage were
dropped on purpose for this phase ("standalone first, then SaaS").

## 4.2 Decisions already made (do not reopen without asking the owner)

| Decision | Why |
|---|---|
| Standalone desktop app first | Lead's wish; hosted-vs-installed is still an open question for the lead, this build = installed |
| **Store nothing**: text, uploads and audio live in RAM; audio deleted after 15 min / Clear now / quit | Privacy promise. Metadata log uses a **whitelist of keys**; a test enforces it |
| Python stays | Heavy work runs in C/C++ inside PyTorch/NumPy. Scale = more worker processes, GPU, smaller/ONNX model |
| UI path: browser page -> pywebview window (done) -> PyInstaller app (Linux build verified, Windows/Mac untested) -> Qt/Tk only if asked | Cheapest route that gives a no-Python install. **Do not rewrite in Tkinter / Tauri / Electron without a reason** |
| A voice only speaks its own language, so mismatched text is **translated first** | Found when English text + Hindi voice only pronounced digits |
| One engine interface; paid APIs and heavy models are optional engines | No single open model does everything |
| All audio-standard numbers live in `vocalis/standards.py` | The lead will send final ranges; only that file should change |
| Cloud engines are opt-in only | They send text off the device, which conflicts with "store nothing" |
| The server listens on 127.0.0.1 only and rejects foreign Host/Origin headers | Local-only security. **Never bind it to 0.0.0.0** |

## 4.3 Folder map

```
vocalis/
  standards.py     numbers for the audio standard + cover rules (edit here when the lead sends ranges)
  options.py       every user setting: Options dataclass, limits, emotion table, from_form(), validated()
  pipeline.py      text -> blocks -> segments -> [translate] -> engine -> master -> verify -> package (parts/zip/LPF)
  mastering.py     resample, trim, room tone, LUFS (pyloudnorm), look-ahead true-peak limiter, encode
  verifier.py      PASS/FAIL checks, MP3 CBR frame parser
  dsp.py           EQ, compressor, de-esser, spectral-gate denoise, pitch (phase vocoder), fades, time stretch
  textproc.py      clean text, chunk on . ! ? and danda, script/language detection
  normalize.py     smart reading: English rules, links/e-mail, silent symbols, pronunciation scanner
  numwords.py      numbers as words (Hindi table + num2words)
  documents.py     txt/md/docx/pdf/epub/html/odt/images -> blocks (zip-bomb + page guards, in memory)
  ocr.py           Tesseract via pytesseract / pypdfium2
  translate.py     plan() decides if/what to translate; Argos and IndicTrans2 backends
  markup.py        emotion markers [sad], SSML-lite
  dialogue.py      "Name: text" speakers, overlaps, quote voice
  pronunciation.py dictionaries
  book.py          audiobook chapter detection and file naming
  id3.py           ID3v2.3 tags with CHAP bookmarks and cover (hand-written)
  lpf.py           W3C LPF package writer
  cover.py         cover image check
  checkpoint.py    OPT-IN crash recovery on disk
  languages.py     preferred engine/translator per language (ORDER is a guess)
  bakeoff.py       blind listening test generator
  jobs.py          in-memory job queue, 1 worker by default, reaper that deletes old audio
  metadata.py      whitelisted usage log
  server.py        FastAPI app (local only)
  cli.py           command line
  desktop.py       pywebview window with browser fallback
  config.py        settings from VOCALIS_* environment variables
  packs.py          Voice packs: catalogue + downloader behind the Voice packs tab (/api/packs)
  engines/         base.py, registry.py, kokoro.py, espeak.py, svara.py, chatterbox.py, azure.py, mock.py
  web/index.html   the whole UI in one file (5 tabs)
tests/             7 test files, 66 tests, about 45 seconds
assets/            icons (PNG, ICO, ICNS) and make_icon.py
installer/         Inno Setup script (DRAFT)
packaging/         make_dmg.sh, make_appimage.sh (DRAFTS)
.github/workflows/build.yml   3-OS build (DRAFT)
launcher.py, build_exe.py/.bat, setup.bat/.sh, run.bat/.sh, requirements*.txt, README.md, CONTEXT.md, docs/
```

## 4.4 How a job flows

1. `POST /api/jobs` (form: text or file + options) -> `options.from_form()` -> `Options.validated()` clamps every value to its limit.
2. `documents.extract_blocks()` makes blocks (heading, paragraph, quote, table...). `book.py` finds chapters in audiobook mode. `dialogue.py` splits speakers.
3. `pipeline.make_spec()` builds the plan; `pipeline.run()` walks segments: `translate.plan()` decides translation -> pronunciation dictionary -> `normalize.normalize()` (numbers/links) -> `normalize.quiet_symbols()` -> chunk to the engine's `max_chars`.
4. Each chunk goes to the engine (`synthesize(text, voice, speed, hint, emotion)` returns samples and a sample rate). Retries happen here.
5. The timeline is assembled (pauses, overlaps), then `mastering` resamples, adds room tone, sets loudness, limits peaks, and encodes with `Options.audio_fmt` (LPF = MP3 inside).
6. The app **decodes its own file, re-measures, lowers the limiter if needed**, and `verifier` returns PASS/FAIL.
7. `pipeline.package()` returns one file, a zip of parts, or an `.lpf`. The job stays in RAM until the reaper, **Clear now**, or quit.

## 4.5 Recipes

**Add a voice engine.** Copy `engines/svara.py` or `engines/espeak.py`. Subclass `Engine`: set `name`, `label`, `max_chars`; implement `available()` (check imports with `importlib.util.find_spec`, never import heavy libraries at module load), `voices()` (return `Voice` objects) and `synthesize()`. Register the class in `engines/registry.py` (`ALL` and the auto order). Add its language names to `LANGUAGE_NAMES` if new. Add it to `languages.ORDER`. Add a test that does not need the model (see svara tests).

**Add a language.** Voice: it comes from an engine. Translation: add the code to `translate.SUPPORTED` (Argos) or `INDIC_T2`. Numbers: add it to `numwords.NUM2WORDS` (or write a table like Hindi) plus `POINT` and `PERCENT`. Script: add it to `translate.NON_LATIN` (and `DEVANAGARI` if it uses that script). Preferred engine: `languages.ORDER`.

**Add an emotion.** Add a row to `options.EMOTIONS` (speed, pitch, pause, EQ values, hint, gain). Add aliases in `markup.py`. For svara add a tag in `svara.TAGS`. Check that `/api/info` and the UI list show it.

**Add an output format.** Add it to `options.FORMATS`; implement encoding in `mastering.encode()` (or package it in `pipeline.package()` like LPF, with `Options.audio_fmt` naming the real encoding); add the option to the UI select and the CLI `--format` choices; test it.

**Change the audio standard.** Edit only `standards.py`; run `pytest`.

**Add a setting.** Add a field to `Options`, parse it in `from_form()`, validate it in `validated()`, add an input to `index.html` (and its id to the list of field ids in the script, next to `CHECKS`), use it in `pipeline.py`, and add a test.

## 4.6 Tests

```
pip install -r requirements.txt -r requirements-dev.txt
pytest -q           # 66 tests, about 45 s, uses the mock engine and (where installed) eSpeak
```

* No test downloads a model. Real engines (Kokoro, svara, Chatterbox, Azure, Argos models, IndicTrans2) are **not exercised by the suite**.
* `test_app_privacy.py` guards the "store nothing" promise: the log keys whitelist and the folder contents. Do not loosen it.
* The `selftest` command had been silently broken by the v1.2 pipeline rewrite and was fixed in v1.3 (test added). Keep it in CI: it is the first thing a new user runs.

## 4.7 Building the no-Python app

1. On the target system: `pip install -r requirements.txt pyinstaller` (plus the optional requirement files you want inside).
2. Optional: `python -m vocalis download-models` so the Kokoro model is copied into `dist/Vocalis/models`.
3. `python build_exe.py` (final, no console) or `python build_exe.py --console --no-models` (test build). `dist/Vocalis/Vocalis selftest` must print `RESULT: PASS`.
4. Wrap: Windows `installer/vocalis.iss` (Inno Setup), Mac `packaging/make_dmg.sh`, Linux `packaging/make_appimage.sh`, or run `.github/workflows/build.yml` from GitHub (Actions tab) to do all three. One workflow (`build-apps`) builds Windows, Mac Apple Silicon and Mac Intel (Linux AppImage script remains a draft). It uses `macos-15-intel` for Intel Macs (`macos-13` was retired by GitHub on 2025-12-04; Intel runners end in Fall 2027) and `macos-latest` for Apple Silicon. Each OS also produces a **portable zip** (unzip and run, no Python) as a fallback if the installer step fails (a Setup.exe over about 2 GB is a risk). On its first GitHub run the Windows tests crashed in FLAC/OGG writing (native libsndfile 'stack overflow'); WAV is now pure Python and FLAC/OGG run on a 64 MB-stack thread. Not yet re-verified on GitHub.

**Verified:** Linux PyInstaller build (271 MB without models), selftest passes, `.lpf` export works from the built binary.
**Not verified (needs real machines):** everything on Windows and macOS, the installer scripts, the GitHub workflow, window icons, code signing.
PyInstaller cannot cross-compile. Windows: unsigned apps show a SmartScreen warning. Mac: signing and notarising need an Apple Developer account (about $99/year); Intel and Apple Silicon need separate builds.

## 4.8 Known issues and risks

| # | Item |
|---|---|
| 1 | **No real model has been run in the build sandbox** (downloads were blocked): Kokoro, svara, Chatterbox, IndicTrans2, Argos models. Voice quality is unjudged |
| 2 | Hindi table in `numwords.py` was written from knowledge, not checked by a native speaker |
| 3 | `languages.ORDER` is a guess. Run the bake-off with native listeners |
| 4 | Link reading works for English voices only. In other languages a translator may also mangle a link |
| 5 | **LPF:** AI-narration platforms may accept only provider-issued LPFs. Check each platform's rules |
| 6 | ACX reportedly requires human narration unless authorised, and "Audible 11 standards" is unidentified. Check before promising acceptance |
| 7 | Cover rules in `standards.COVER` are from memory of ACX-style rules: confirm |
| 8 | Loudness profiles conflict (LUFS -18..-16 vs RMS -23..-18). The lead must choose |
| 9 | svara is 3.3B parameters: slow on CPU, big. IndicTrans2's Indic-to-English model may be gated on huggingface.co |
| 10 | Offline Argos does not cover Tamil, Telugu, Marathi, Gujarati, Kannada, Malayalam, Punjabi, Odia (IndicTrans2 does, once installed) |
| 11 | Emotion and age presets on Kokoro/eSpeak are approximations |
| 12 | Cloning needs consent; the app asks, the legal duty is the owner's and client's. Copyrighted textbooks and school-student audiences raise copyright and children's-data (DPDP) questions |
| 13 | The first job is slow (model load). A "Loading model" message and per-step timings are not built yet |

## 4.9 Next steps (suggested order)

1. (v1.4) Run `make_setup.bat` on a real Windows PC: it has never been executed. Then check Indian English: install Indian voices, `python -m vocalis speak --voice svara:en_female --text "Rs 1,50,000 on 03/04/2026"`, listen.
1. Build and test on a real **Windows** PC: `setup.bat`, selftest, one English and one Hindi clip through the verifier, then the exe and the installer.
2. Same on a **Mac** (Apple Silicon first).
3. On a GPU machine: install `requirements-indic.txt`, run `python -m vocalis bakeoff --lang hi-IN` and have 3 native speakers score it; update `languages.ORDER`.
4. Fix any real-model integration errors (svara, IndicTrans2, Chatterbox), then add small tests that mock the model call.
5. Ask the lead: which loudness profile, the final ranges, which Indian languages beyond Hindi, hosted or installed, retention window, budget/GPU, what LPF is needed for, and what "DLL" means.
6. Add the "Loading model" message and timings; code signing; Inno/dmg/AppImage polish.
7. Later: Qt/Tk native UI if asked; SaaS phase (accounts, Razorpay, GST invoices, DPDP privacy law, monitoring), parked.

## 4.10 Working rules for whoever continues

* Be honest about what was tested and what was not. Do not claim success without running it.
* Keep every standard number in `standards.py`.
* Do not break the privacy test or the local-only server rule.
* Keep answers to the owner short and plain; he writes fast informal English and likes tables and beginner-level steps.
* Run the full test suite before handing over, and update `CONTEXT.md` and these docs.
