# Vocalis Standalone: CONTEXT FILE (paste this whole file into any AI to continue the work)

Version 1.4.0. Last updated 2026-11-24. Owner: Vedansh. Work for a lead. Planning docs by @purav (9 to 10 Nov 2026).
Longer docs are in `docs/`: 01 requirements, 02 beginner setup, 03 every feature, 04 developer handoff. This file is the short version.

## 0. Instructions to the AI reading this
* The owner writes fast, informal, typo-heavy English / Hinglish. Give SHORT, DIRECT answers, plain language, tables for comparisons, beginner-level steps.
* Be honest about what was tested and what was not. Never claim success without running it.
* Do not reopen the decisions in section 2 without asking. Do not break existing tests (run `pytest -q`, 66 tests, about 45 s).
* Keep every audio-standard number in `vocalis/standards.py`.

## 1. What this is
A standalone desktop-style text-to-speech tool, like WinZip/WinRAR: give it text or a file, get an audio file that meets an audio standard.
**It stores no user content** (only whitelisted metadata). Runs locally on 127.0.0.1, opens in its own window (pywebview), falls back to the browser.
It replaces an earlier SaaS demo (FastAPI + Redis/RQ + Postgres + S3 + Razorpay + Next.js, never run on a real machine); accounts, billing, queue and storage were dropped on purpose ("standalone first, then SaaS").

## 2. Decisions already made
* Standalone first, installed on the user's computer (hosted vs installed is still an open question for the lead).
* Store nothing: text, uploads and audio stay in RAM; audio auto-deleted after 15 min (VOCALIS_RETENTION_SECONDS), on "Clear now", or on quit. Metadata log `~/.vocalis/metadata.jsonl` uses a whitelist of keys (a test enforces it). Optional crash-recovery checkpoint and saved cloned voices are opt-in exceptions.
* Python stays (heavy work is C/C++ inside PyTorch/NumPy). UI path: browser -> pywebview window (done) -> PyInstaller app (Linux verified; Windows/Mac untested) -> Qt/Tk only if the lead asks. **Recommended stack: Python + pywebview + PyInstaller + installer. Not Tkinter, Tauri or Electron.**
* A voice only speaks its own language, so text in another language is translated first.
* One engine interface; heavy/paid engines optional. Cloud engines are opt-in because they send text off the device.
* Server only on 127.0.0.1; rejects foreign Host/Origin. Never 0.0.0.0.

## 3. Audio standard (all numbers in `vocalis/standards.py`; the lead sends final ranges later)
44.1 kHz, mono, MP3 192 kbps CBR or WAV 16-bit (also FLAC, OGG, LPF); true peak <= -3 dBFS (limiter aims -3.5); noise floor <= -60 dB (room tone at -72 dB fills silences);
start silence 1-5 s (aims 1.25), end 3.5-5 s (aims 4.0), measured at -60 dB; **max 60 min per file, longer work is split into Part 1, Part 2, Part 3 (zip)**.
Two loudness profiles because the specs conflict: "lead" = -18..-16 LUFS (aims -17); "acx" = RMS -23..-18 dB (aims -20.5), start silence 0.5-1 s, end 1-5 s.
Speech cannot normally meet both. OPEN: which is the real target. After encoding the app re-decodes its own file, re-measures, and lowers the limiter if MP3 overshoot breaks the peak rule.

## 4. Architecture (package `vocalis/`)
standards | options (all settings, limits, emotions, from_form/validated, `audio_fmt`) | pipeline (text -> blocks -> segments -> translate -> engine -> master -> verify -> package) |
mastering | verifier | dsp | textproc | normalize (English rules, links/e-mail, quiet_symbols, scanner) | numwords (Hindi table + num2words) | documents | ocr | translate (Argos + IndicTrans2) |
markup | dialogue | pronunciation | book | id3 | lpf | cover | checkpoint | languages (ORDER guess) | bakeoff | jobs | metadata | server (FastAPI) | cli | desktop | config |
engines/ base, registry, kokoro, espeak, svara, chatterbox, azure, mock | web/index.html (one file, 5 tabs: Make audio, Pronunciation, Voice cloning, Cover image check, Check an audio file).
Top level: launcher.py, build_exe.py/.bat, setup.bat/.sh, run.bat/.sh, requirements*.txt (core, voices, translate, indic, ocr, cloning, dev), README.md, docs/, assets/ (icons), installer/, packaging/, .github/workflows/, tests/.

## 5. What exists (summary; full list in docs/03)
* Input: text, txt, md, docx, pdf, epub, html, odt, scanned images/PDFs (OCR). Queue for many files. 2,000,000 characters, 25 MB.
* Output: MP3, WAV, FLAC, OGG, **LPF** (W3C audiobook package: publication.json + toc.html + cover + MP3 tracks), mono/stereo. LPF caveat: AI-narration platforms may accept only provider-issued LPFs.
* Voices: Kokoro (default: en-US, en-GB, hi, es, fr, it, pt-BR; Hindi graded C), eSpeak (~29 languages, robotic), svara-TTS (19 Indian languages, emotion tags), Chatterbox (cloning, 23 languages), Azure (cloud, opt-in). Gender filter, Preview, engine lock.
* Translation: Argos (offline) + IndicTrans2 (offline, Indian languages). Devanagari voices read Devanagari text as typed.
* 12 emotion settings (neutral + 11 incl. angry), whole text or per sentence `[sad]`; style/age/tone presets (APPROX on Kokoro/eSpeak). Speed .75-1.5, **pitch -12..+12 semitones**, gain +-12 dB, pauses .1-3 s, EQ/compressor/de-esser/denoise/fades, SSML-lite, pronunciation dictionaries.
* Smart reading: numbers/dates/currency/units/maths/chemistry (English); **numbers as words in hi, es, fr, it, pt, de, bn, te, kn, nl, pl, tr, sv, ru, ja, ko, ar**; **links and e-mail read in full / domain only / skipped (English voices)**; brackets, braces and markup symbols silent (brackets and dashes become pauses); long digit strings digit by digit.
* Audiobook mode (chapter files named Preview, Opening Credits, Preface, Table of Content, Chapter N_ Name, Closing Credits + report), ID3 chapter bookmarks, QC_report.html, Bookmarks.txt, metadata.json, master file; multi-speaker dialogue with overlaps; project save/load; retries; opt-in checkpoints; cover check; "check an audio file" tab.
* CLI: app, serve, voices, speak, verify, selftest, languages, bakeoff, download-models, download-translation [--langs] [--indictrans]. Local HTTP API on the same port. **No .dll** (CLI, local API or Python import instead; the owner has not said what he means by "DLL").
* Icon: assets/vocalis.png/.ico/.icns (redraw: `python assets/make_icon.py`).

## 6. Status (honest)
TESTED (66 pytest tests pass; Linux sandbox): pipeline with mock engine and real eSpeak speech (all checks pass in MP3 and WAV), live HTTP flow, local-only access, no content in logs, part splitting, docx tables, OCR with real Tesseract, translation planning (stand-in translator), LPF structure and API export, link/e-mail/symbol rules, multilingual numbers, svara token mapping and prompt, language registry, bake-off page, PyInstaller Linux build (271 MB, selftest PASS, LPF export from the built binary), `selftest` command (was broken by the v1.2 rewrite, fixed in v1.3).
NOT TESTED: any real neural model (Kokoro, svara, Chatterbox, IndicTrans2, Argos models: downloads were blocked), Azure with a real key, Windows .bat scripts / exe / installer, Mac .dmg, AppImage, the GitHub workflow, pywebview window, PDFs on messy real files, speed/capacity/cost numbers, native-speaker listening tests, the ICSE Class 9 Ch.3 .docx (never attached). The Hindi number table has not been checked by a native speaker. `languages.ORDER` is a guess.

## 7. Model decision (researched Nov 2026; recheck licences, they change)
No single open model does everything. Kokoro = default (English US/UK, fr, es, it, pt, hi weak). svara-TTS (Apache-2.0, 3.3B, GPU) = Indian languages: decide by a native-listener **bake-off** (`python -m vocalis bakeoff --lang hi-IN`). Chatterbox (MIT) = cloning/emotion/23 languages. Azure (paid cloud) = AU/CA/IN accents, German, Punjabi, real styles. ElevenLabs/Sarvam not built. XTTS, Voxtral, Fish, Higgs excluded (non-commercial). IndicTrans2 (MIT) for English <-> Indian-language translation; NLLB is non-commercial.
Cautions: ACX reportedly requires human narration unless authorised (verify); "Audible 11 standards" is unidentified; cloud engines conflict with store-nothing; cloning needs consent.

## 8. Next steps
1. Real Windows test (`setup.bat`, selftest, English + Hindi clips through the verifier), then exe + installer; same on Mac.
2. GPU machine: `pip install -r requirements-indic.txt`, `download-translation --indictrans`, Hindi bake-off with 3 native speakers, update `languages.ORDER`.
3. Fix real-model integration errors; add mocked tests.
4. Ask the lead (section 9). 5. "Loading model" message + per-step timing (first job is slow). 6. Code signing. 7. Later: Qt/Tk UI if asked; SaaS phase (accounts, Razorpay, GST invoices, DPDP law, monitoring) is parked.

## 9. Questions still open with the lead
Hosted or installed? Which loudness profile and the final ranges (after Diwali)? Which Indian languages beyond Hindi? Retention window? Budget/GPU? What platform is LPF for (provider-issued needed?) and what does "DLL" mean? What is "Audible 11 standards"? Natural German/Punjabi engine? Cover rules confirmed? Is copyrighted school textbook content and a school-student audience acceptable (copyright, DPDP children's data)?

## 10. How to run
Make the installer (Windows, easiest): double-click `make_setup.bat` -> `installer\Output\Vocalis-Setup.exe`.
Finished app: install and open (no Python). From source, Windows: install Python 3.12 (tick Add to PATH) -> `setup.bat` (answer Y) -> `run.bat`. Mac/Linux: `./setup.sh` then `./run.sh`. Tests: `pip install -r requirements-dev.txt; pytest`.
Build the app: `python build_exe.py` on each OS (`--console --no-models` for a test build), then installer/vocalis.iss, packaging/make_dmg.sh, packaging/make_appimage.sh, or the GitHub workflow.

## v1.4 changes (Indian English + simpler setup.exe)
- **Indian English (en-IN)**: `normalize.normalize(text, "en-IN")` now reads numbers the Indian way (1,50,000 = one lakh fifty thousand; crore), `Rs`/`₹` as rupees and paise, `₹5 lakh` = five lakh rupees, dates day-first (03/04/2026 = third of April). Years and 10-digit phone numbers are left alone. en-US/en-GB rules unchanged.
- Voices for Indian English: svara-TTS (accent label "Indian English"), Azure Neerja/Prabhat (cloud). Indian languages are labelled accent "Indian". Azure fallback list now has Hindi, Bengali, Tamil, Telugu, Marathi, Gujarati, Kannada, Malayalam, Urdu, Punjabi voices (names from memory, check against Microsoft's list).
- UI: language list shows Indian English first, then Indian languages; default is en-IN when a voice exists; if no Indian voice is installed, "English (India)" / "Hindi" show greyed out with a how-to instead of being hidden (`registry.missing_indian()`).
- `python -m vocalis download-models --indian` downloads svara-TTS + SNAC (about 7 GB). setup.bat / setup.sh ask "Install Indian voices? [y/N]".
- **make_setup.bat** (new): one double-click on Windows builds the app, runs the built app's selftest, installs Inno Setup with winget if missing, and writes `installer\Output\Vocalis-Setup.exe`. `make_setup.bat lean` skips the natural voices. installer/vocalis.iss got an AppId, per-user install option and modern wizard. build_exe.py now also bundles snac when installed.
- NOT TESTED in v1.4: make_setup.bat on real Windows (written, never run), any Indian voice model (still no downloads in the sandbox), the full pytest suite (the build sandbox had no numpy/fastapi, only normalize tests and a compile check were run), Azure Indian voice names, UI changes in a real window.
- Still true: there is NO small CPU-only Indian-accent English voice. Without svara / Azure the app cannot speak with an Indian accent (Kokoro has none). Do not claim otherwise.

## Build fixes (after v1.3h)
- Workflow: natural voices and the portable zip are now opt-in (smaller, faster default build); pip cache on; artifacts uploaded uncompressed; Mac Intel skips natural voices (PyTorch has no Intel-Mac wheels, the likely cause of its earlier failure).
- Selftest now exports MP3, WAV, FLAC and OGG, so a missing audio DLL in the packaged app fails the build instead of reaching users.
- make_dmg.sh uses PyInstaller's own .app and stops if signing fails; build_exe.py has --keep-cache; vocalis.iss notes the 2 GB single-installer limit.
- **Indic Parler-TTS was removed** (engine, pack, setup steps, tools/ scripts, tests) because it ran out of memory on low-RAM PCs. Kokoro, eSpeak, Chatterbox, svara and Azure are unchanged.
