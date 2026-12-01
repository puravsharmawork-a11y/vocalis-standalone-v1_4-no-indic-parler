# Requirements check: TTS_Tool_Requirements.docx + For_TTS.docx  vs  Vocalis Standalone

Legend: DONE = built and tested here. APPROX = built, but approximated (see note). PARTIAL = works with limits. OPEN = not done / needs a decision.

## TTS_Tool_Requirements.docx
| Requirement | Status | Notes |
|---|---|---|
| Languages: Hindi, English, French, German, Italian, Tamil, Gujarati, Bengali, "all foreign languages" | PARTIAL | Natural voices (Kokoro): English US/UK, Hindi, French, Italian, Spanish, Portuguese. **German, Tamil, Gujarati, Bengali, Punjabi and ~20 more have only the robotic eSpeak voice** (or the heavy svara-TTS model for Indian languages). A natural German voice needs a new engine (paid API or another model). |
| Male / female voices, accents | DONE / PARTIAL | Male and female for every language. Accents: US vs UK English, Brazilian Portuguese; Indian English only through svara-TTS or Azure. |
| Audiobook file names: Preview, Opening Credits, Preface, Table of Content, Chapter 1_ Chapter Name, Closing Credits | DONE | Audiobook mode, delivered as a zip with `_report.txt`. |
| Pause at start and end of each chapter name, and at start and end of the book | DONE | 1.25 s start silence and 4 s end silence on every file; adjustable pause after the chapter title (0.1-3 s). |
| Import TXT, DOCX, EPUB, editable PDF | DONE | Scanned PDFs need OCR: not built. |
| Detect chapters, headings, subheadings | DONE (heuristic) | DOCX/EPUB headings, Markdown #, and "Chapter N", Preface, Contents, Epilogue etc. in English, Hindi, French, German, Spanish, Italian. Test on your real books. |
| Clean page numbers, headers/footers, unwanted characters | DONE | Footnotes and web links are not removed. |
| Copy and paste text | DONE | |
| Download MP3, WAV, "LPF", ZIP | PARTIAL | MP3, WAV, FLAC, OGG, ZIP built. **"LPF" is not a known audio format: probably FLAC or a typo. Ask the lead.** |
| Max 60 minutes per file | DONE | Longer chapters split into "(part 2)" files. |
| RMS -23 to -18 dB adjustment | DONE | Profile "Audiobook style". |
| Peak max -3 dB | DONE | True-peak limiter. |
| Noise floor below -60 dB | DONE | Quiet room tone under everything, measured and checked; optional noise reduction. |
| Loudness measurement (LUFS) | DONE | Shown on every file. |
| Automatic normalisation | DONE | Can be switched off for manual volume. |
| Audio compression, peak limiter, equaliser (bass/mid/treble), de-esser, background noise reduction | DONE | Own numpy/scipy code (no GPL audio libraries). Noise reduction is a simple spectral gate. |
| Automatic silence detection, fade in/out | DONE | |
| Consistent levels across chapters | DONE | Every file normalised to the same target; `_report.txt` shows the spread. |
| Distortion and clipping detection | PARTIAL | Clipping detected. True distortion (THD) is not measured. |
| Voice library with preview | DONE | Gender filter, Preview button per voice. |
| Speed 0.75x-1.5x, pitch -4 to +4, gain -12 to +12 dB | DONE | Limits enforced. |
| Voice tone, emotional expression | APPROX | The voices have no real emotion control. Presets change speed, pitch, pauses and EQ. |
| Custom pronunciation dictionary | DONE | Own tab; saved as a settings file. |
| Sentence and paragraph pause control 0.1-3 s | DONE | |
| Mono / stereo | DONE | Stereo is the mono voice on two channels (true stereo needs a different voice source). Loudness is measured as real stereo. |
| Audiobook cover image validation | DONE (rules to confirm) | 2400-3200 px square, RGB, JPEG/PNG, up to 10 MB: from memory of ACX-style rules; confirm on the platform's page. Rules live in `standards.py`. |

## For_TTS.docx (interface wishes)
| Wish | Status | Notes |
|---|---|---|
| Add text or upload a document | DONE | |
| Pick a language, then voices (young, old, kid, female, male) | APPROX | Gender is real. Kid/young/senior are pitch/speed/EQ presets on the same voice. |
| Narration style: story, teaching, explaining | APPROX | Presets for speed, pauses and tone. |
| Preview before converting | DONE | Per-voice Preview and a Preview button using your text and settings. |
| Adjust speed | DONE | |
| Convert easily, download | DONE | |
| Languages French, German, Punjabi, Hindi, Spanish | PARTIAL | French, Spanish, Hindi natural (Hindi quality = Kokoro grade C, test it). **German and Punjabi: robotic eSpeak only for now.** |

## Open decisions for the lead
1. "LPF" format: what is meant? 2. Audio profile: RMS -23..-18 (this document) or LUFS -18..-16 (his checker): they conflict, which is the target? 3. Natural German and Punjabi voices: paid API or another model? 4. Confirm cover-image rules. 5. 60-minute limit replaces the earlier 120 minutes: confirm.
