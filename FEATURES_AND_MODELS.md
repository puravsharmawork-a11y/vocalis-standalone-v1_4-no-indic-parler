# Vocalis: your big feature list, what is built, and which model to use

Status words: **BUILT+TESTED** (ran here, automatic tests), **BUILT, UNTESTED** (written, but needs a real model / key / machine I did not have),
**APPROX** (works, but is an approximation), **NOT BUILT**.

## 1. Feature table

| # | Feature you listed | Status | What exists / what is missing |
|---|---|---|---|
| 1 | English accents (India, USA, UK, Australia, Canada...), male + female | PARTIAL | **USA + UK: BUILT+TESTED** (Kokoro, 14 US and 10 UK voices, local). **India:** svara-TTS (local, BUILT, UNTESTED) or Azure en-IN. **Australia, Canada, Ireland, NZ, South Africa, Singapore...:** only through **Azure (cloud)**, BUILT, tested with a fake service only. Local alternative: clone a voice with that accent (needs the speaker's permission). |
| 2 | Custom voice cloning and brand voice | BUILT, UNTESTED | Chatterbox engine, consent box, saved voice profiles, delete button, brand settings (speed/pitch/emotion/tone/pauses) saved with the voice. Needs `pip install chatterbox-tts` and a GPU for practical speed. |
| 3 | Emotion engine: happiness, sadness, excitement, empathy, seriousness, curiosity, fear, storytelling, motivation; whole passage or one sentence | BUILT+TESTED / APPROX | All 9 plus calm. Whole text (dropdown) or per sentence (`[sad]` markers, or a button). In Kokoro/eSpeak it is **approximated** with speed, pitch, pause length and EQ. **Real** emotion: Azure styles (cloud) and Chatterbox intensity dial (local, untested). |
| 4 | Precision editing: speed, pitch, volume, emphasis, silence, sentence delivery, phonetic pronunciation, reusable dictionaries, visual SSML controls | BUILT+TESTED | Sliders for speed/pitch/volume/pauses; SSML-lite (`break`, `prosody`, `emphasis`, `sub`, `say-as`, `phoneme`) turned into this tool's own controls; buttons that insert the tags; named, reusable dictionaries with import/export. Limits: SSML is a subset; IPA phonemes only work in Kokoro (`[word](/ipa/)`), others read the written word; emphasis is approximated. |
| 5 | Audiobook studio: chapters, character voices, consistent narration, intro/outro, bookmarks, metadata, master file | BUILT+TESTED (mostly) | Chapter detection; files named Preview, Opening Credits, Preface, Table of Content, Chapter N_ Name, Closing Credits; character voices (script mode + a voice for quoted speech); ID3 tags (title, author, album, track, year, publisher, cover) in MP3; `Bookmarks.txt`; one continuous master file with chapter bookmarks inside (up to 2 hours); `metadata.json`; project settings file. **Not built:** automatic who-said-what inside normal prose (you mark speakers with `Name:` lines or use the quote voice), spoken-music intros. |
| 6 | Document import with headings, paragraphs, quotations, tables, footnotes, reading order; OCR | BUILT+TESTED / PARTIAL | DOCX, PDF, EPUB, TXT, MD, HTML, ODT, and images/scans via **OCR (tested with a real Tesseract run)**. Headings, paragraphs, quotes (read as text), tables (row by row), reference markers and footnote numbers removed. **Limits:** footnotes printed at page bottoms in PDFs are not separated; multi-column PDFs may read in the wrong order; RTF not supported. |
| 7 | Multi-speaker dialogue / podcast: hosts, guests, narrators, interruptions, natural pauses, persistent identities | BUILT+TESTED | `Name: text` lines, a voice and pitch per speaker, pause between turns, `--` makes the next speaker overlap (tested), project file keeps the cast. Different engines can be mixed in one script. |
| 8 | Audio mastering and compliance (Audible/ACX), background-noise check, loudness, peak, silence, clipping, export presets, quality report | BUILT+TESTED / OPEN | Everything measured and fixed; PASS/FAIL per file; **QC_report.html** before delivery. Presets: **ACX/Audible** (fixed this round: start silence 0.5-1 s as ACX requires) and the lead's checker. **"Audible 11 standards": I could not identify it. Please send the document or link.** More platform presets can be added in `standards.py` once the numbers are known. |
| 9 | Unlimited-length manuscripts, batch, retries, checkpoints, consistent voices | BUILT+TESTED / PARTIAL | Chapters and 60-minute parts are processed one at a time (limit raised to 2,000,000 characters); batch queue (many files at once); automatic retries; **opt-in** crash recovery (saves finished chapters to disk, deleted when the job ends); same voice and settings across chapters. Limit: everything is held in memory, so a 10-hour book needs a computer with plenty of RAM, and parts split at 60 minutes have a short pause, not a seamless join (a master file joins chapters seamlessly). |
| 10 | AI pronunciation intelligence: names, terms, acronyms, maths, dates, currency, chemical formulas, multilingual words; previews; project dictionaries | BUILT+TESTED (rule-based) | A scanner lists them with suggested spoken forms, you listen and add them to a dictionary. Reading rules for money, dates, units, maths, chemical formulas and acronyms (English only). It is rule-based, **not an AI model**: names get no suggestion, and ambiguous dates (03/04/2026) are left for you. |

## 2. Which model to use (the honest answer)

**No single open model does all ten things.** The best set-up is a mix, which is what this build does, with one interface for all of them:

| Need | Best choice | Where it runs | Built here? |
|---|---|---|---|
| Everyday natural narration (English US/UK, Hindi, French, Spanish, Italian, Portuguese) | **Kokoro-82M** (Apache-2.0) | Your computer, CPU is fine | Yes, the default. Hindi is its weak spot (graded C by the author), so listen first |
| Voice cloning, brand voice, emotion intensity, 23 languages incl. Hindi | **Chatterbox** (MIT licence, from Resemble AI) | Your computer, GPU advised | Built, **untested** |
| Indian languages (Tamil, Telugu, Bengali, Marathi, Gujarati, Kannada, Malayalam, Punjabi, Odia) | **svara-TTS** (Apache-2.0) free, or **Sarvam Bulbul** (paid) | Your computer (heavy) / cloud | svara built, **untested**. Sarvam not built |
| Australian, Canadian, Irish, NZ, South African, Indian English; natural German and Punjabi; real speaking styles | **Azure Speech** (paid) | Cloud: **text is sent to Microsoft** | Built, tested with a fake service only. Needs your key |
| Real emotion across many languages, best cloning quality | **ElevenLabs** (paid) | Cloud | Not built |
| Dialogue / podcasts | Any voices mixed (built); a dedicated dialogue model such as **Dia** is worth testing later | - | Mixing built |
| Robotic fallback for ~29 languages | **eSpeak NG** | Your computer | Yes, tested |

Excluded because of licence (per your planning notes): Voxtral TTS, Fish Audio S2, Higgs Audio (non-commercial), XTTS-v2 (non-commercial). Model pages change fast: recheck licences and language lists before you promise a client anything (a web guide I read claimed more Kokoro languages than the author lists, so I did not trust it).

**Two cautions from my research:**
1. Meeting the technical audio spec is not the same as being accepted. A third-party summary says ACX requires human narration unless the publisher is authorised. **Check the platform's current policy on synthetic narration before you build a business on it.**
2. Cloning and brand voices need the speaker's consent. The app asks for it, but the legal responsibility is yours and the client's.

**My recommendation:** local-first (Kokoro + eSpeak) for normal work, add Chatterbox on a GPU machine for cloning, and switch on Azure only for the accents and languages the free models lack, with the client's agreement that text goes to Microsoft.

## 3. Things I could not test (be careful)
Kokoro, Chatterbox (no model downloads in my sandbox), Azure (no key, only a fake service), the Windows scripts and exe, real books and messy PDFs, and listening quality of any voice. Run `python -m vocalis selftest`, then try one chapter before a big job.

## 4. Questions for the lead
1. What is "Audible 11 standards"? 2. What is the "LPF" download format? 3. LUFS (-18..-16) or RMS (-23..-18) as the target? 4. Is a cloud engine (Azure) acceptable, given "store nothing"? 5. Is synthetic narration accepted by the platforms you target? 6. Natural German/Punjabi: paid API OK?
