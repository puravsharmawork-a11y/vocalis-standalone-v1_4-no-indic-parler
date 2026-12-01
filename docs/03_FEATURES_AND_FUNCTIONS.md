# 3. Vocalis: Everything it can do

Version 1.3.0. Vocalis is a standalone text-to-speech tool, like WinZip or WinRAR: give it text or a file, get an audio file that meets an audio standard.
It **stores no user content** (text, uploads and audio stay in memory only).

**Status words:** **TESTED** = ran here with automatic tests. **UNTESTED** = written, but needs a real model, key or machine that was not available.
**APPROX** = works, but only approximates the real thing. **NOT BUILT**.

## 3.1 The five tabs

| Tab | What it does |
|---|---|
| **Make audio** | Text or files in, audio out. Voices, languages, emotions, speed, pitch, effects, audiobook mode, dialogue, queue for many files, project save/load |
| **Pronunciation** | Scan the text for names, numbers, acronyms and chemical formulas; hear them; save fixes in named dictionaries |
| **Voice cloning** | Make a voice from a short recording (needs consent tick). UNTESTED |
| **Cover image check** | Checks an audiobook cover (format, size, colour mode) against ACX-style rules. Rules from memory: **confirm** against the platform's page |
| **Check an audio file** | Upload any audio file and get PASS or FAIL for every quality rule |

## 3.2 What you can put in

| Input | Status |
|---|---|
| Typed or pasted text | TESTED |
| `.txt`, `.md` (headings kept) | TESTED |
| `.docx` (headings, paragraphs, quotes, tables in reading order) | TESTED |
| `.pdf` (page numbers and repeated headers removed; footnote and citation clean-up option) | TESTED on test files; messy real PDFs UNTESTED |
| `.epub`, `.html`, `.odt` | TESTED |
| Scans and pictures (`.png .jpg .tif .bmp`, and PDFs without text) through OCR | TESTED with a real Tesseract run (needs Tesseract installed) |
| Many files at once (queue) | TESTED |
| Longest text | 2,000,000 characters (setting). Largest upload 25 MB (setting) |

## 3.3 Voices and languages

| Engine | Where it runs | Languages / accents | Status |
|---|---|---|---|
| **Kokoro** (default) | Your computer, CPU is fine | English US (14 voices) and UK (10 voices), Hindi, Spanish, French, Italian, Brazilian Portuguese. **Hindi is graded C by its author: listen first** | English TESTED as a design; model itself UNTESTED here |
| **eSpeak NG** | Your computer | About 29 languages including most Indian ones. **Robotic** fallback | TESTED |
| **svara-TTS** (new) | Your computer, GPU advised | 19 Indian languages + Indian English: Hindi, Bengali, Marathi, Telugu, Kannada, Tamil, Gujarati, Malayalam, Punjabi, Assamese, Nepali, Sanskrit, Bhojpuri, Magahi, Chhattisgarhi, Maithili, Bodo, Dogri. Male and female. Emotion tags | Token logic TESTED; the model UNTESTED |
| **Chatterbox** | Your computer, GPU advised | 23 languages, **voice cloning**, emotion intensity | UNTESTED |
| **Azure Speech** (paid, opt-in) | Cloud: **text is sent to Microsoft** | Australian, Canadian, Irish, Indian English, German, Punjabi, real speaking styles | Tested with a fake service only |
| Sarvam Bulbul, ElevenLabs | Cloud | | NOT BUILT |

Voice list can be filtered by language and **gender**; every voice has a **Preview** button. Voice engines can be **locked** so one engine is used for the whole job.
`python -m vocalis languages` shows the preferred engine and translator for each language. The order is a **guess**; use the bake-off (3.9) to decide.

## 3.4 Translation (write English, hear Hindi)

A voice only speaks its own language, so text in a different language is **translated first**, then spoken.

| Translator | Covers | Status |
|---|---|---|
| **Argos Translate** (offline) | Hindi, Bengali, Urdu, Spanish, French and more (not Tamil, Telugu, Marathi, Gujarati, Kannada, Malayalam, Punjabi, Odia) | TESTED with a stand-in translator; real models UNTESTED |
| **IndicTrans2** (offline, MIT) | English to and from Hindi, Bengali, Tamil, Telugu, Marathi, Gujarati, Kannada, Malayalam, Punjabi, Odia, Assamese, Nepali, Urdu, Sanskrit, Maithili, Dogri, Bodo. Indian-to-Indian goes through English | UNTESTED with real weights |

* Used automatically when installed, Argos is the fallback. Translation setting: "Translate automatically", "Read exactly as typed", or "Translate from English".
* Marathi, Nepali, Bhojpuri and other Devanagari voices read Devanagari text as typed (no translation).
* If neither translator covers a language, you get a clear message, not silence.

## 3.5 Emotion, tone and voice variations

* **12 emotion settings** (neutral plus 11): neutral, calm, happy, sad, excited, empathetic, serious, curious, fearful, angry, storytelling, motivational.
* Apply to the whole text (dropdown) or one sentence at a time with markers such as `[sad]` or the helper buttons.
* **Honest note:** Kokoro and eSpeak have no real emotion switch, so emotions are **APPROX** (speed, pitch, pause and EQ changes).
  Real emotion comes from svara tags, Azure styles or the Chatterbox intensity dial.
* **Style, age, tone presets** (e.g. child, old, storyteller): also **APPROX** (speed, pitch, EQ). A truly child or elderly voice needs cloning or a cloud voice.

## 3.6 Controls

| Control | Range |
|---|---|
| Speed | 0.75x to 1.5x |
| **Pitch** | **-12 to +12 semitones** (per job, per speaker, per sentence) |
| Volume (gain) | -12 to +12 dB |
| Sentence / paragraph pause | 0.1 to 3 seconds |
| Effects (TESTED) | EQ, compressor, de-esser, noise reduction (spectral gate), pitch shift, fades |
| SSML-lite markup | `break`, `prosody`, `emphasis`, `sub`, phoneme-style spelling, with helper buttons |
| Pronunciation dictionaries | Named lists in `~/.vocalis/dictionaries`, one default list in `pronunciation.txt` |

## 3.7 Reading text properly (smart reading)

| Feature | Detail |
|---|---|
| **Links and e-mail addresses** (English voices) | Read in full ("h t t p s colon slash slash w w w dot example dot com ..."), or website name only, or skipped. Setting "Links and e-mail addresses" |
| **Symbols not spoken** | Brackets, braces and markup characters (`( ) { } [ ] * # _`) are silent. Brackets and dashes become a short pause. Works for all languages |
| **Numbers** | English: numbers, dates, currency, units, maths, chemical formulas, acronyms. Other languages: numbers, decimals and percent as words in that language (Hindi has its own table: **needs a native-speaker check**; es, fr, it, pt, de, bn, te, kn, nl, pl, tr, sv, ru, ja, ko, ar via `num2words`) |
| Long digit strings (phone numbers, ids) | Read digit by digit |
| Pronunciation scanner | Lists names, terms, acronyms, maths, dates, currency, formulas and links with a suggested spoken form |
| Sentence flow | Text is cut at full stops, question marks, exclamation marks and the Hindi danda; commas and colons give natural pauses |

## 3.8 Audiobook, dialogue and long work

| Feature | Detail | Status |
|---|---|---|
| **Audiobook mode** | Finds chapters. Files are named *Preview, Opening Credits, Preface, Table of Content, Chapter N_ Name, Closing Credits*, with a report file | TESTED |
| **60-minute rule** | No audio file is longer than 60 minutes. Longer work is split at sentence or chapter ends into **Part 1, Part 2, Part 3...** (zip) | TESTED |
| Multi-speaker dialogue | `Name: text` lines, a voice and pitch per speaker, pause between turns, `--` makes the next speaker overlap, quotation text can use a different voice | TESTED |
| Metadata and bookmarks | ID3 tags with chapter bookmarks and cover, `Bookmarks.txt`, `metadata.json`, a master file | TESTED |
| Retries and **opt-in crash recovery** | Failed sentences retry; a checkpoint on disk is optional (it is off by default because of "store nothing") | TESTED |
| Project save / load | A project file you save yourself; no browser storage | TESTED |
| QC report | `QC_report.html` with every check per file | TESTED |

## 3.9 Output files and quality rules

**File types:** MP3 (192 kbps constant), WAV (16-bit), FLAC, OGG, and **LPF**. Mono or stereo.

**LPF** is the W3C audiobook package: a ZIP with `publication.json`, `toc.html`, the cover and MP3 tracks (one per part or chapter).
**Caution:** some AI-narration platforms accept only an LPF issued by their own approved provider. An LPF made by Vocalis has the right shape but is not provider-issued.

**Audio standard** (all numbers live in `vocalis/standards.py`; the lead's final ranges are still awaited):

| Rule | Value |
|---|---|
| Sample rate / channels | 44.1 kHz, mono (stereo optional) |
| True peak | at most -3 dBFS (limiter aims at -3.5) |
| Noise floor | at most -60 dB (room tone at -72 dB fills silences) |
| Silence at start / end | 1 to 5 s (aims 1.25) and 3.5 to 5 s (aims 4.0), measured at -60 dB |
| Longest file | 60 minutes |
| **Profile "lead"** | -18 to -16 LUFS (aims -17); RMS shown as information |
| **Profile "acx"** | RMS -23 to -18 dB (aims -20.5); start silence 0.5 to 1 s, end 1 to 5 s |

The two loudness profiles cannot both be met by normal speech, so one must be chosen (**open question for the lead**).
After encoding, the app **re-decodes its own file, re-measures it and lowers the limiter if MP3 overshoot breaks the peak rule**. The result is PASS or FAIL per check.

## 3.10 Privacy

* Runs only on your computer (127.0.0.1). Other websites and computers cannot reach it.
* No text, file names, audio or IP addresses are saved. Audio is deleted after 15 minutes, on **Clear now**, or on quit.
* Only a usage log is kept (`~/.vocalis/metadata.jsonl`) with a fixed list of safe fields (counts, timings, loudness numbers). An automatic test enforces this.
* Exceptions you switch on yourself: cloud voices (Azure) send text away; the crash-recovery checkpoint writes to disk; saved cloned voices live in `~/.vocalis/voices`.

## 3.11 Tools for developers and testers

| Command | Purpose |
|---|---|
| `python -m vocalis` (or `app`) | Open the window |
| `serve` | Start without a window |
| `voices` | List voices |
| `speak --text/--file --voice ... --format ...` | Make audio from the command line |
| `verify FILE` | Check an audio file against the standard |
| `selftest` | Quick health test of the whole pipeline |
| `languages` | Preferred engine and translator per language |
| `bakeoff --lang hi-IN --out DIR` | Blind listening test of every installed voice; score sheet for native speakers |
| `download-models`, `download-translation [--langs hi,bn] [--indictrans]` | Fetch models |

A local HTTP API (same port) powers the window, so other programs on the same computer can call it. There is **no .dll**: the options are the command line, the local API, or importing the Python package.

## 3.12 Not built, not done

* Windows / Mac installers have not been built or tested on real machines (drafts exist).
* Native-speaker listening tests (especially Hindi).
* Sarvam, ElevenLabs engines; load testing; cost per audio minute.
* A native Qt/Tk interface (the window is a web page inside pywebview; rewrite only if the lead asks).
* Accounts, billing, queue and storage for a hosted version (parked "SaaS phase").
