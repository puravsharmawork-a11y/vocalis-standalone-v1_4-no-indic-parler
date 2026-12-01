# Vocalis Standalone

Turn text or a document (.txt, .docx, .pdf, .md) into speech, in many languages, as an audio file that
meets the audio standard (44.1 kHz, mono, MP3 192 kbps CBR or WAV 16-bit, loudness, true peak, noise
floor, silence at start and end). It works like WinZip or WinRAR: you give it a file, it gives you a result,
and **it keeps nothing**.

It runs only on your own computer. No account, no database, no cloud, no internet needed after setup.

---

## 1. What it does with your data (the privacy rules)

| Thing | What happens |
|---|---|
| Your text and uploaded file | Held in memory while the job runs, then dropped. Never written to disk. |
| The generated audio | Held in memory only. Deleted when you click **Clear now**, after 15 minutes, or when you quit. |
| File names, text previews, IP addresses | Never recorded. |
| **Metadata** (the only thing saved) | One line per job in `metadata.jsonl`: time, voice, language, character count, file type, audio length, run time, loudness and peak, pass/fail. No content. |
| Network | The app listens on `127.0.0.1` only (this computer). Other websites and computers are refused. |

Where is the metadata file? Windows: `C:\Users\YOURNAME\.vocalis\metadata.jsonl`; Mac/Linux: `~/.vocalis/metadata.jsonl`.
Turn it off completely: set `VOCALIS_METADATA=off` (see section 7). Change the 15-minute window:
`VOCALIS_RETENTION_SECONDS=600`.

---

## 2. Setup from zero (Windows)

You need: Windows 10 or 11, an internet connection **for setup only**, about 3 GB of free disk space, and
8 GB of RAM or more recommended for the natural voices.

1. **Install Python.** Go to https://www.python.org/downloads/ and download **Python 3.12** (3.11 also works).
   Do **not** use 3.13 yet (the natural-voice library may not support it).
   Run the installer. On the very first screen, **tick "Add python.exe to PATH"**, then click *Install Now*.
2. **Unzip Vocalis.** Right-click `vocalis-standalone.zip` -> *Extract All*. Put the folder somewhere simple,
   like `C:\Vocalis`.
3. **Run setup.** Open the folder and double-click **`setup.bat`**. A black window opens and installs things.
   - When it asks *"Install the natural voices?"*, type **Y** and press Enter (about 1-2 GB, takes a while).
   - It finishes with a self-test. You should see `RESULT: PASS`.
4. **Start the app.** Double-click **`run.bat`** (or the *Vocalis* icon the setup put on your Desktop).
   **Vocalis opens in its own window** (title bar, no browser, no address bar). If a window cannot open on your computer, it falls back to your browser at `http://127.0.0.1:8765`.
5. **Stop the app.** Click **Quit** in the page (or close the black window).

If Windows SmartScreen says "unknown publisher" for `setup.bat`, click *More info* -> *Run anyway*
(the files are plain text; you can open them in Notepad to read them).

## 3. Setup from zero (Mac / Linux)

1. Install Python 3.11 or 3.12 (Mac: https://www.python.org/downloads/ ; Ubuntu: `sudo apt install python3 python3-venv`).
2. Unzip, open a Terminal in the folder, then:
   ```
   chmod +x setup.sh run.sh
   ./setup.sh
   ./run.sh
   ```

---

## 2b. Make Vocalis-Setup.exe (for the person who builds the app)

1. On a Windows PC with Python 3.12 installed (tick *Add to PATH*), open the project folder.
2. Double-click **`make_setup.bat`** (small test version: open a Command Prompt there and run `make_setup.bat lean`).
3. Wait (about 20-60 minutes, big downloads). It builds the app, tests the built app, installs the free Inno Setup tool by itself if needed, and opens the folder with **`Vocalis-Setup.exe`**.
4. Give that one file to users. They double-click it. They do not need Python.

If a step fails it stops and tells you which one. (Written for v1.4, not yet run on a real Windows PC.)

## 2c. Indian English and Indian voices

Indian English means the Indian accent **and** Indian reading rules. The rules work with every voice: `1,50,000` is read "one lakh fifty thousand", `Rs 5 lakh` is "five lakh rupees", `03/04/2026` is "third of April 2026".
The **accent** needs an Indian voice. These are optional and big (about 9 GB, NVIDIA GPU recommended): during `setup.bat` answer **Y** to *Install Indian voices*, or run `python -m vocalis download-models --indian`. A cloud option is Azure (Neerja, Prabhat); it sends your text to Microsoft.
Until one is installed, *English (India)* and *Hindi* appear greyed out in the language list with a note.

## 3b. What is new in this version (from the two requirement documents)

Full list with honest status: see **REQUIREMENTS_CHECK.md**. In short: audiobook mode (chapter files with the standard names, credits, table of content,
preview), EPUB import, PDF/page-number cleanup, voice list with gender filter and **Preview** buttons, pitch, volume, pauses, narration style / age / tone / emotion
presets, equaliser, compression, de-esser, noise reduction, fades, mono/stereo, FLAC, pronunciation dictionary, cover-image check, 60-minute files, clipping check.

## 3c. Version 1.2: the studio features (full table in FEATURES_AND_MODELS.md)

* **Emotions:** pick one for the whole text, or write `[sad]`, `[excited]`, `[happy]`, `[empathetic]`, `[serious]`, `[curious]`, `[fearful]`, `[storytelling]`, `[motivational]`, `[calm]`, `[neutral]` before a sentence. The effect lasts until the next marker or the end of the paragraph.
* **SSML:** start the text with `<speak>` and end with `</speak>`. Supported: `<break time="500ms"/>`, `<prosody rate="slow" pitch="+2st" volume="+3dB">`, `<emphasis level="strong">`, `<sub alias="...">`, `<say-as interpret-as="characters">`, `<phoneme alphabet="ipa" ph="...">`. The buttons above the text box insert these for you.
* **Script / podcast mode:** tick it, write one turn per line (`Host: Welcome to the show.`), click *Detect speakers*, choose a voice (and pitch offset) for each. End a line with `--` and the next speaker will cut in. Save the cast with *Save project settings* and load it next time.
* **Characters in a novel:** tick *Voice for quoted speech* to read anything in quotation marks with a second voice.
* **Pronunciation:** the Pronunciation tab has named dictionaries (one per book or brand), a *scan* that finds names, acronyms, money, dates, units, maths and chemical formulas, lets you listen and add them. Numbers, money, dates, units, maths, formulas and acronyms are also read smartly in English automatically (turn off under Advanced).
* **Audiobook extras:** cover image embedded in each MP3, ID3 tags (title, author, album, track, year, publisher), `Bookmarks.txt`, `metadata.json`, `QC_report.html`, and an optional continuous master file with chapter bookmarks (up to 2 hours).
* **Big projects:** drop many files at once (they run one after another in the queue); failed sentences are retried automatically; *Large project safety* saves finished chapters to disk so a crash can resume (deleted when the job ends, or press *Delete saved progress*).
* **Documents:** also HTML, ODT and images/scans. Scans need OCR (below).

### OCR (reading scanned pages and photos of text)
1. Install the free **Tesseract** program: Windows: https://github.com/UB-Mannheim/tesseract/wiki (tick the Hindi and other languages you need, and add it to PATH); Mac: `brew install tesseract tesseract-lang`; Linux: `sudo apt install tesseract-ocr tesseract-ocr-hin`.
2. In the environment: `pip install -r requirements-ocr.txt`. Restart the app. Scanned PDFs and image files are then read automatically (choose the scan language under Advanced if needed).

### Voice cloning and brand voice
Needs a computer with a GPU for practical speed: `pip install -r requirements-cloning.txt` (about 5 GB). Then open the **Voice cloning** tab, upload a clean 10-30 second recording, tick the consent box, name it. The recording is saved on your computer until you delete it, and outputs carry an inaudible watermark. **Only clone voices you own or have permission to use.** *Untested here.*

### Cloud voices (Azure): extra accents and languages, but your text leaves the computer
Set `VOCALIS_AZURE_KEY` and `VOCALIS_AZURE_REGION` (from your Microsoft Azure Speech resource) before starting. Australian, Canadian, Irish, Indian, New Zealand and other English accents, German, Punjabi and real speaking styles then appear, marked with a cloud icon. Every sentence you convert with such a voice is sent to Microsoft. Leave the variables unset to stay fully offline. *Tested with a fake service only.*

## Documents

| File | What it is |
|---|---|
| `docs/01_SYSTEM_REQUIREMENTS.md` | Which computers, space, memory, internet, dependencies, settings |
| `docs/02_SETUP_GUIDE_BASIC.md` | Very basic setup steps and fixes for beginners |
| `docs/03_FEATURES_AND_FUNCTIONS.md` | Everything the software can do, with test status |
| `docs/04_DEVELOPER_HANDOFF.md` | For the next developer: architecture, recipes, risks, next steps |
| `CONTEXT.md` | Short file to paste into any AI to continue the work |

## 3d. Version 1.3 (this update)

| What | Where |
|---|---|
| **LPF download** (W3C audiobook package: MP3 audio + publication.json + toc.html + cover) next to MP3 / WAV / FLAC / OGG | "File type" list, `--format lpf` on the command line |
| Links and e-mail addresses are read out in full (or website name only, or skipped) | "Links and e-mail addresses" setting, English voices |
| Brackets, braces and markup symbols are not spoken; brackets and dashes become a short pause | "Do not speak brackets..." tick box (all languages) |
| Pitch range widened to -12 .. +12 semitones | Pitch slider |
| Icon (PNG, ICO, ICNS) | `assets/` (redraw with `python assets/make_icon.py`) |
| Space / dependency guide | SYSTEM_REQUIREMENTS.md |
| DRAFT installer script and 3-OS build workflow (not tested) | `installer/vocalis.iss`, `.github/workflows/build.yml` |

LPF note: some AI-narration platforms accept only an LPF issued by their own approved provider. A package made here is a valid-shaped package, not a provider-issued one. Check the platform's rules.
Files longer than 60 minutes are still split into Part 1, Part 2... and each part is one track inside the LPF.

## 3e. Version 1.3 (second part): languages, numbers, Indian voices, bake-off

| What | How |
|---|---|
| **Numbers in other languages** (digits, 1,250, 3.5%, percent) are read as words in the voice's language | Hindi has its own built-in table (**please have a native speaker check it**); es, fr, it, pt, de, bn, te, kn, nl, pl, tr, sv, ru, ja, ko, ar use the `num2words` package. Links and e-mail addresses inside the text are left alone. |
| **svara-TTS engine** (19 Indian languages, emotion tags, Apache-2.0) | `pip install -r requirements-indic.txt`. 3.3B model: GPU strongly recommended. **Not tested here (model could not be downloaded): judge by ear.** |
| **IndicTrans2 translation** (English <-> Indian languages, MIT licence) | `pip install -r requirements-indic.txt`, then `python -m vocalis download-translation --indictrans`. Used automatically when installed; Argos stays as the fallback. **Not tested here with the real model.** |
| Marathi / Nepali / Bhojpuri etc. voices read Devanagari text as typed (before, Hindi-script text sent to them tried to "translate") | automatic |
| **Angry** emotion added (12 emotion settings with neutral); svara maps emotions to its tags, other engines approximate | Emotion list, `[angry]` marker |
| **Language registry**: preferred voice engine and translator per language | `python -m vocalis languages` |
| **Bake-off**: same sentences, every installed voice for a language, blind labels, score sheet for native listeners | `python -m vocalis bakeoff --lang hi-IN --out bakeoff_hindi`, then open `index.html` |
| Packaging scripts: Windows installer (Inno Setup), Mac `.dmg`, Linux AppImage, and a GitHub workflow that builds all three | `installer/`, `packaging/`, `.github/workflows/build.yml` (**drafts, not tested on real Windows/Mac**) |

The preferred-engine order in `vocalis/languages.py` is a **guess** from model cards. Run the bake-off with native listeners and edit `ORDER` there.

## 4. Using the app

1. **Give it text**: drop a file onto the dashed box, or type/paste in the big box.
2. Pick the **language** and a **voice** (if you paste Hindi, Tamil, etc., it offers to switch the language for you).
3. Choose **speed** and **file type** (MP3 is the audiobook route, WAV is the mastering route).
4. Click **Generate audio**. A progress bar shows the work.
5. Listen in the page, click **Download**, then **Clear now** when finished.
6. Under the player is the **Audio standard check**: every rule with PASS / FAIL, like the lead's checker.

The second tab, **Check an audio file**, tests *any* WAV/MP3/OGG (even one made by another tool) against the standard.

Very long text is split automatically into files of at most **60 minutes** and delivered as one `.zip`.
Documents: .txt .md .docx (headings, tables in order) .pdf (editable, not scans) .epub. Page numbers and running headers in PDFs are removed.

**Audiobook mode** (tick the box under "Output"): the book is split into chapters and delivered as a zip with files named
`Preview`, `Opening Credits`, `Preface`, `Table of Content`, `Chapter 1_ Chapter Name` ..., `Closing Credits`, plus `_report.txt` (PASS/FAIL per file and
a level-consistency check). Chapters are found from Word heading styles, EPUB headings, Markdown `#`, or lines like "Chapter 3: Title" (also Hindi, French, German,
Spanish, Italian). Fill in title/author/narrator for the credits; credits wording exists for English, Hindi, French, German, Spanish, Italian, Portuguese
(for other languages type your own credits text). Each file starts with 1.25 s and ends with 4 s of quiet; the chapter name is followed by a pause you can set.

**Shape the voice:** speed 0.75-1.5x, pitch -4 to +4 semitones, volume -12 to +12 dB, pauses 0.1-3 s, narration style (story / teaching / explaining),
voice age (kid / young / adult / senior), tone and emotion. These last four are approximations built from speed, pitch, pauses and EQ, not real emotion in the voice.
**Advanced:** compression, de-esser, noise reduction, 3-band equaliser, fades, automatic normalisation on/off, mono/stereo, audio standard profile.
The **Pronunciation** tab holds your word list (`Dr. => Doctor`). The **Cover image check** tab tests a cover against the cover rules.
Keep in mind: moving the volume slider with normalisation on shifts the target, so the file can then fail the standard check (that is shown honestly).

## 4b. Why English text in a Hindi voice used to only say the numbers (and the fix)

A voice can only pronounce **its own language**. A Hindi voice cannot read English words, so it skipped them and only said the digits.
It does not translate by itself. Now the app does it for you:

* Pick a Hindi voice and paste English text -> the app **translates it to Hindi first, then speaks it**. The page tells you when this happens.
* The setting **"If text and voice language differ"** has three choices: *Translate automatically* (default), *Read exactly as typed*, *Translate from English*.
* Translation runs **on your computer** (Argos Translate), so nothing is sent anywhere. Install it in setup (answer **Y** to translation) or later:
  `pip install -r requirements-translate.txt` then `python -m vocalis download-translation --langs hi,bn,ur` (one-time download, needs internet).
* Offline translation covers **Hindi, Bengali, Urdu, Spanish, French, German, Italian, Portuguese** (and English).
  It does **not** cover Tamil, Telugu, Marathi, Gujarati, Kannada, Malayalam, Punjabi, Odia. For those, paste text already written in that language
  (the app then reads it as is), or ask for a translation engine to be added (IndicTrans2 or a paid API; a paid API would send text off the computer).
* Machine translation is not perfect. Have a Hindi speaker read the translated audio before you promise quality.
* If translation is needed but not installed, the app now says so clearly instead of producing wrong audio.

## 5. Languages and voices

| Engine | Languages | Quality | Needs |
|---|---|---|---|
| **Kokoro** (recommended) | English US/UK, Hindi, Spanish, French, Italian, Portuguese (BR) | Natural. Hindi voices are graded only "C" by the model's author: **listen before you promise it** | Setup option "natural voices" |
| **eSpeak NG** (optional fallback) | ~20 incl. Hindi, Bengali, Tamil, Telugu, Marathi, Gujarati, Kannada, Malayalam, Punjabi, Odia, Assamese, Nepali, Urdu | Robotic but understandable, instant | Install eSpeak NG from https://github.com/espeak-ng/espeak-ng/releases (Windows) or `sudo apt install espeak-ng` / `brew install espeak-ng` |

The app uses whatever is installed. Run `python -m vocalis voices` to list them. To add another Indian
language properly, add a new engine file (see `vocalis/engines/base.py`, about 30 lines).

Hindi mixed with English in one sentence is read by the Hindi voice, so English words may sound off. Split such text by language when quality matters.

### Voice packs: users download only what they need

The **Voice packs** tab lists each voice and translation model with its size, the languages it covers and a Download / Cancel / Remove button, with a progress bar and plain messages
(no internet, not enough disk space, interrupted download = it continues where it stopped). A voice that is not downloaded yet is marked in the voice list.

* A voice model speaks many languages at once (svara: 19), so it cannot be split by language. Translation packs are one per language.
* The installer contains only the program parts. Build the small installer with `make_setup.bat nomodels`; models are saved in the `models` folder inside the app folder.

## 6. The audio standard

All numbers are in **one file: `vocalis/standards.py`**. When your lead sends the final ranges after Diwali, edit that file only.

What every file gets: resampled to 44.1 kHz, mono, loudness set, a look-ahead limiter keeps the true peak at -3.5 dBFS
(limit -3), a very quiet room tone (-72 dB) fills silence, **1.25 s of quiet at the start and 4 s at the end**
(rules: 1-5 s and 3.5-5 s), MP3 192 kbps **constant** bitrate (or WAV 16-bit). After encoding the app
**re-reads its own file** and tightens the peak if the MP3 overshot.

Two profiles (Advanced menu), because the two specs in the project documents disagree:

* **Lead's checker** (default): integrated loudness -18 to -16 LUFS (aims at -17). RMS is shown as information.
* **Audiobook style**: RMS -23 to -18 dB (aims at -20.5). LUFS is shown as information.

Speech cannot normally satisfy "-18..-16 LUFS" *and* "RMS at or below -18 dB" together, so each profile requires its own meter. Ask the lead which one is the real target.

Command-line check of any file: `python -m vocalis verify myfile.mp3`

## 7. Settings (optional)

Set before starting. Windows (in a Command Prompt): `set VOCALIS_PORT=9000`. Mac/Linux: `export VOCALIS_PORT=9000`.

| Name | Default | Meaning |
|---|---|---|
| `VOCALIS_PORT` | 8765 | Port number |
| `VOCALIS_ENGINES` | auto | e.g. `kokoro,espeak` |
| `VOCALIS_RETENTION_SECONDS` | 900 | How long finished audio waits in memory |
| `VOCALIS_METADATA` | on | `off` stops the metadata log |
| `VOCALIS_MAX_CHARS` | 200000 | Largest input (about 3.5 hours of audio) |
| `VOCALIS_MAX_UPLOAD_MB` | 25 | Largest uploaded file |
| `VOCALIS_WORKERS` | 1 | Jobs at the same time (more = more RAM and CPU fighting; find the best number by testing) |

## 8. Command line (optional)

```
python -m vocalis                    open the app window
python -m vocalis serve              open it in your web browser instead
python -m vocalis voices             list voices
python -m vocalis speak --voice kokoro:af_heart --file chapter.docx --out chapter.mp3
python -m vocalis verify chapter.mp3
python -m vocalis selftest           quick end-to-end check
python -m vocalis download-models    fetch the Kokoro model for offline use
```
(Activate the environment first: Windows `.venv\Scripts\activate`, Mac/Linux `source .venv/bin/activate`.)

## 9. Troubleshooting

* **"python is not recognized"** - Python was installed without "Add to PATH". Re-run the Python installer, choose *Modify*/*Repair*, tick the PATH box.
* **Only test tones, no speech** - no speech engine installed. Re-run setup and answer Y to natural voices, or install eSpeak NG.
* **Natural voices fail to install** - check you are on Python 3.11/3.12 (`python --version`), then run `.venv\Scripts\pip install -r requirements-voices.txt` and read the error. The app still works with eSpeak.
* **Hindi voice errors or says nothing** - Kokoro's Hindi needs the eSpeak library; recent `misaki` packages include it. If not, install eSpeak NG (section 5) and restart.
* **First job is slow** - the model loads on first use (10-60 s). Later jobs are faster.
* **No window appears** - the app falls back to your browser; if that does not open either, go to http://127.0.0.1:8765 yourself. For a window-only error, run `python -m vocalis serve`.
* **Port in use** - set `VOCALIS_PORT=9000`.

## 9b. Make a real Vocalis.exe (Windows) - double-click app, no Python needed for the user

Do this **on a Windows PC, after `setup.bat` has worked and `run.bat` opens the app** (PyInstaller cannot build Windows programs from Mac/Linux).

1. Double-click **`build_exe.bat`**. It installs the build tools and builds a *test* version with a black console window,
   so you can see errors. It takes 5-20 minutes.
2. Run `dist\Vocalis\Vocalis.exe`. Generate one English and one Hindi clip. If something is missing, the black window shows the error.
3. When it works, open a Command Prompt in the folder and run:
   ```
   .venv\Scripts\activate
   python build_exe.py
   ```
   This builds the final version with **no black window** and copies the Kokoro model into `dist\Vocalis\models`, so it works offline.
4. Give people the whole folder `dist\Vocalis` (zip it). They double-click **`Vocalis.exe`**. Keep the folder together.
   Expect a large folder (1-3 GB with the natural voices). First start can take 20-60 seconds.
5. Translation in the exe: the translation models live in your user profile (not inside the exe), so run `python -m vocalis download-translation` on each computer, or tell me and I will bundle them.
6. Optional: put a `vocalis.ico` icon in an `assets` folder before building to give the program an icon.
   Optional: make a proper installer (Setup.exe) with the free Inno Setup program pointed at `dist\Vocalis`.

Windows may warn "unknown publisher" for an unsigned program; that is normal until you buy a code-signing certificate.
Antivirus programs sometimes flag freshly built PyInstaller programs; whitelist the folder or sign the exe.
Windows needs the free "WebView2 Runtime" for the window (already included in Windows 11 and updated Windows 10); if the window is blank, install it from Microsoft.

## 10. Honest status of this build

Tested in the build sandbox with real speech from eSpeak NG (English and Hindi), mock audio and 46 automated tests: mastering, MP3 CBR 192 kbps /
44.1 kHz / mono, loudness, true peak, noise floor, start and end silence, 2-hour splitting, document reading (txt, docx with tables and headings, epub, PDF cleaning), audiobook file naming and chapter files, all effects, stereo, FLAC, cover check, preview, translation planning and the translate-then-speak flow (with a stand-in translator),
privacy (no content in logs or on disk), local-only access, and the web page's API.

**Packaging:** I built the PyInstaller program on Linux with the core libraries and it ran and passed its self-test and served the page. The Windows `.exe`, the pywebview window and the Kokoro voices inside the package are **untested**; on first build expect to fix missing-file errors (the `--console` test build is for that).

**Not tested:** real Argos translation models (the download host was blocked in the sandbox), so the translate step was only tested with a stand-in translator.

**Not tested** (the sandbox had no access to the model downloads or a Windows machine): Kokoro voices,
the Windows `.bat` scripts and shortcut, PDF extraction on real documents, running on a real laptop, the load/capacity numbers,
and the ICSE Class 9 Chapter 3 .docx (it was not attached). Expect small fixes on the first real run: run `python -m vocalis selftest` first.
Loudness values on real Kokoro speech should be checked with the verifier; speech with very high peaks makes the limiter work harder.

Still to decide with the lead (from the planning notes): hosted tool vs installed app (this build is the installed app), final audio ranges,
which Indian languages beyond Hindi, and a listening test by native speakers for every language you promise.
Not built: OCR for scanned PDFs, true emotion/age voices, natural German/Punjabi voices, THD distortion measurement, voice cloning (out of scope for consent and legal reasons). Also untested on real books: chapter detection on messy PDFs.

## 11. Licences (check before selling)

Kokoro model: Apache-2.0. eSpeak NG: GPL-3.0 (it is run as a separate program, not bundled).
Python libraries (FastAPI, NumPy, SciPy, soundfile, pyloudnorm, python-docx, pypdf, lameenc/LAME) have their own licences, so check them
and each model's current terms before shipping a paid product. The planning notes say the same.

## 12. Folder map (new in 1.2: markup.py, normalize.py, dialogue.py, id3.py, checkpoint.py, ocr.py, engines/azure.py, engines/chatterbox.py)

```
setup.bat / setup.sh      one-time install
run.bat / run.sh          start the app (window)
build_exe.bat / .py       make Vocalis.exe (Windows)
launcher.py               entry point for the exe
vocalis/standards.py      ALL audio numbers (and cover-image rules)
vocalis/dsp.py            EQ, compressor, de-esser, noise reduction, pitch
vocalis/book.py           chapters -> numbered audiobook files
vocalis/options.py        every control + the style/age/tone/emotion presets
vocalis/pronunciation.py  custom pronunciation dictionary
vocalis/cover.py          cover image check
vocalis/mastering.py      loudness, limiter, silence, encoding
vocalis/verifier.py       the PASS/FAIL checker
vocalis/pipeline.py       text -> (translate) -> audio file(s)
vocalis/translate.py      offline translation so text matches the voice language
vocalis/engines/          voices (Kokoro, eSpeak, svara, test tone)
vocalis/desktop.py        the app window (pywebview)
vocalis/web/index.html    the screen inside the window
tests/                    automatic tests (pip install -r requirements-dev.txt; pytest)
```
