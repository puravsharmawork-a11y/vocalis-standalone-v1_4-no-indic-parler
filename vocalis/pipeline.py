"""text / chapters / scripts -> (translate) -> speech -> effects -> loudness -> encode -> verify -> package.
Audio stays in memory (unless the opt-in checkpoint option is on)."""
import dataclasses
import html
import io
import json
import re
import time
import zipfile
from dataclasses import dataclass, field
from typing import Callable

import numpy as np
import soundfile as sf

from . import book, checkpoint, dialogue, dsp, id3, lpf, markup, normalize
from . import mastering as m
from . import pronunciation
from . import translate as tr
from .documents import Block, strip_citations
from .engines import get_registry
from .options import EMOTIONS, Effective, Options, clamp, resolve
from .standards import Standard
from .textproc import clean_text
from .verifier import Report, analyze

SENT = re.compile(r"(?<=[.!?\u2026\u0964\u0965\u061f\u06d4\u3002\uff01\uff1f])\s+")
MASTER_MAX_SECONDS = 2 * 3600


@dataclass
class JobSpec:
    tracks: list                      # list[book.Track]
    opts: Options
    std: Standard
    translate_from: str | None = None
    audiobook: bool = False
    notes: list = field(default_factory=list)
    single_name: str = "vocalis_audio"
    preview: bool = False
    meta: "book.Meta | None" = None
    cover: bytes | None = None
    cover_mime: str = "image/jpeg"


@dataclass
class OutFile:
    name: str
    data: bytes
    report: Report
    seconds: float
    pcm: np.ndarray | None = None


@dataclass
class Output:
    data: bytes
    filename: str
    content_type: str
    files: list
    audio_seconds: float
    run_s: float = 0.0
    translated: bool = False
    notes: list = field(default_factory=list)
    extras: list = field(default_factory=list)       # names of non-audio / master files inside the zip

    @property
    def reports(self):
        return [f.report for f in self.files]

    @property
    def parts(self):
        return len(self.files)

    @property
    def passed(self) -> bool:
        return all(f.report.passed for f in self.files)

    @property
    def metrics(self) -> dict:
        r = self.files[0].report.metrics
        return {"lufs": r["lufs"], "rms_db": r["rms_db"], "true_peak_db": r["true_peak_db"]}


@dataclass
class Seg:
    text: str
    pause: float
    voice_key: str
    emotion: str = "neutral"
    speed: float = 1.0
    pitch: float = 0.0
    gain_db: float = 0.0


def split_sentences(text: str, max_chars: int) -> list[str]:
    out: list[str] = []
    for s in SENT.split(text.replace("\n", " ").strip()):
        s = s.strip()
        while len(s) > max_chars:
            cut = s.rfind(" ", 0, max_chars)
            cut = cut if cut > 0 else max_chars
            out.append(s[:cut].strip())
            s = s[cut:].strip()
        if s:
            out.append(s)
    merged: list[str] = []                       # glue tiny fragments ("Dr.", "No.") to their neighbour
    for s in out:
        if merged and (len(merged[-1]) < 12) and len(merged[-1]) + len(s) < max_chars:
            merged[-1] = f"{merged[-1]} {s}"
        else:
            merged.append(s)
    return [s for s in merged if any(ch.isalnum() for ch in s)]


# ---------------------------------------------------------------- segmenting
class Ctx:
    def __init__(self, o: Options, translate_from, reg):
        self.o, self.reg, self.translate_from = o, reg, translate_from
        self.eff = resolve(o)
        self.rules = pronunciation.parse("\n".join(o.pronunciation)) if o.pronunciation else []

    def voice_key(self, block: Block) -> tuple[str, dict]:
        if block.speaker:
            cfg = self.o.speakers.get(block.speaker) or self.o.speakers.get(block.speaker.lower()) or {}
            key = cfg.get("voice")
            if key in self.reg.voices:
                return key, cfg
            return self.o.voice, cfg
        return self.o.voice, {}

    def prep(self, text: str, voice, spell: bool = False) -> str:
        if self.translate_from and tr.base(voice.language) != self.translate_from and not spell:
            text = " ".join(tr.translate_text(c, self.translate_from, tr.base(voice.language)) for c in split_sentences(text, 450))
        text = pronunciation.apply(text, self.rules)
        if self.o.smart_normalize and not spell:
            text = normalize.normalize(text, voice.language, self.o.url_mode)
        if self.o.silent_symbols and not spell:
            text = normalize.quiet_symbols(text)
        return text


def block_segs(block: Block, ctx: Ctx) -> list[Seg]:
    o, eff, reg = ctx.o, ctx.eff, ctx.reg
    if block.kind in ("title", "sub"):
        voice = reg.voice(o.voice)
        text = ctx.prep(block.text, voice)
        return [Seg(text, eff.title_pause if block.kind == "title" else eff.title_pause * 0.7, o.voice,
                    speed=eff.speed_base, pitch=eff.pitch_base)]
    key, cfg = ctx.voice_key(block)
    text, interrupted = block.text, False
    if block.speaker and re.search(r"(--|\u2014)\s*$", text):
        text, interrupted = re.sub(r"\s*(--|\u2014)\s*$", "", text), True
    parts: list[tuple[str, str]] = []              # (text, voice_key)
    if o.quote_voice in reg.voices and not block.speaker and not markup.has_markup(text):
        parts = [(t, o.quote_voice if q else key) for t, q in dialogue.split_quotes(text)]
    else:
        parts = [(text, key)]
    segs: list[Seg] = []
    for part, vkey in parts:
        voice = reg.voice(vkey)
        max_chars = reg.engine_for(voice).max_chars
        for run in markup.runs_for(part):
            if not run.text:
                extra = run.pause_after or 0.0
                if segs:
                    segs[-1].pause += extra
                else:
                    segs.append(Seg("", extra, vkey))
                continue
            emo_name = run.emotion or o.emotion
            emo = EMOTIONS.get(emo_name, EMOTIONS["neutral"])
            spk_pitch = float(cfg.get("pitch", 0) or 0)
            spk_speed = float(cfg.get("speed", 1) or 1)
            speed = clamp(eff.speed_base * emo[0] * run.rate * spk_speed, 0.5, 2.0)
            pitch = clamp(eff.pitch_base + emo[1] + run.pitch + spk_pitch, -12.0, 12.0)
            sents = split_sentences(ctx.prep(run.text, voice, run.spell), max_chars)
            for i, s in enumerate(sents):
                segs.append(Seg(s, eff.sentence_pause * emo[5], vkey, emo_name, speed, pitch, run.gain_db))
            if sents and run.pause_after is not None:
                segs[-1].pause += run.pause_after
    if segs:                                         # the end of the paragraph / turn
        emo = EMOTIONS.get(segs[-1].emotion, EMOTIONS["neutral"])
        base = o.turn_pause if block.speaker else eff.paragraph_pause
        segs[-1].pause = (-0.3 if interrupted else max(segs[-1].pause, base * emo[5]))
    return segs


def synth(seg: Seg, ctx: Ctx):
    voice = ctx.reg.voice(seg.voice_key)
    engine = ctx.reg.engine_for(voice)
    for attempt in range(3):                         # automatic retries
        try:
            with ctx.reg.lock:
                audio, sr = engine.synthesize(seg.text, voice, seg.speed, ctx.eff.hint, seg.emotion)
            break
        except ValueError:
            raise
        except Exception:
            if attempt == 2:
                raise
            time.sleep(0.3 * (attempt + 1))
    if abs(seg.pitch) >= 0.05:
        audio = dsp.pitch_shift(audio, sr, seg.pitch)
    if seg.gain_db:
        audio = (audio * 10 ** (seg.gain_db / 20)).astype("float32")
    return audio, sr


# ---------------------------------------------------------------- mastering a part
def finalize_part(speech: np.ndarray, std: Standard, o: Options, eff: Effective, keep_pcm: bool = False):
    sr = std.sample_rate
    x = dsp.denoise(speech, sr, o.denoise)
    x = dsp.equalize(x, sr, *eff.eq)
    x = dsp.deess(x, sr, o.deess)
    x = dsp.compress(x, sr, o.compress)
    if not np.isfinite(x).all():                              # safety net: never let a bad value silence a file
        x = np.nan_to_num(x, nan=0.0, posinf=0.0, neginf=0.0)
    ch = 2 if o.channels == "stereo" else 1
    ceiling = std.tp_ceiling
    data, report, full = b"", None, None
    for _ in range(4):
        full, _g = m.build_master(x, std, ceiling, o.normalize, o.gain_db, ch, o.fade_in_ms, o.fade_out_ms)
        data = m.encode(full, o.audio_fmt, std)
        report = analyze(data, std, ch)
        tp = report.metrics["true_peak_db"]
        if tp <= std.tp_max - 0.05 or not o.normalize and o.gain_db > 0:
            break
        ceiling -= (tp - (std.tp_max - 0.3))
    return data, report, (m.to_int16(full) if keep_pcm else None)


def _decode_pcm(data: bytes):
    try:
        x, _ = sf.read(io.BytesIO(data), dtype="int16", always_2d=False)
        return x
    except Exception:
        return None


def _spec_key(spec: JobSpec) -> str:
    o = spec.opts
    d = dataclasses.asdict(o)
    d["pronunciation"] = "\n".join(o.pronunciation)
    return checkpoint.job_key(json.dumps(d, sort_keys=True, default=str), spec.std.name, str(spec.translate_from))


# ---------------------------------------------------------------- the job
def run(spec: JobSpec, progress: Callable[[int, str], None] = lambda p, msg: None) -> Output:
    t0 = time.perf_counter()
    reg = get_registry()
    o, std = spec.opts, spec.std
    if spec.preview:
        std = dataclasses.replace(std, start_silence_target=0.3, end_silence_target=0.6)
    ctx = Ctx(o, spec.translate_from, reg)
    eff = ctx.eff
    limit_s = std.max_file_minutes * 60 - std.start_silence_target - std.end_silence_target - 5
    total_chars = max(1, sum(len(b.text) for t in spec.tracks for b in t.blocks))
    done_chars = 0
    keep_pcm = bool(o.master and spec.audiobook)
    jkey = _spec_key(spec) if o.checkpoint else ""
    files: list[OutFile] = []
    resumed = 0

    for track in spec.tracks:
        tkey = ""
        if o.checkpoint:
            tkey = checkpoint.track_key(jkey, track.name, "\n".join(f"{b.kind}|{b.speaker}|{b.text}" for b in track.blocks))
            saved = checkpoint.load(jkey, tkey)
            if saved:
                for it in saved:
                    files.append(OutFile(it["name"], it["data"], Report.from_dict(it["report"]), it["seconds"],
                                         _decode_pcm(it["data"]) if keep_pcm else None))
                resumed += 1
                done_chars += sum(len(b.text) for b in track.blocks)
                progress(2 + int(done_chars / total_chars * 93), f"Resumed from saved progress: {track.name[:40]}")
                continue
        before = len(files)
        pieces: list[tuple] = []
        cur_s, part = 0.0, 1

        def flush(last: bool, track=track):
            nonlocal pieces, cur_s, part
            if not any(a is not None and len(a) for a, _, _ in pieces):
                pieces, cur_s = [], 0.0
                return
            speech = m.assemble(pieces, std)
            data, rep, pcm = finalize_part(speech, std, o, eff, keep_pcm)
            name = track.name if (last and part == 1) else f"{track.name} (part {part})"
            files.append(OutFile(name, data, rep, len(speech) / std.sample_rate, pcm))
            pieces, cur_s, part = [], 0.0, part + 1

        for block in track.blocks:
            for seg in block_segs(block, ctx):
                if not seg.text.strip():
                    pieces.append((None, std.sample_rate, seg.pause))
                    cur_s += max(seg.pause, 0)
                    continue
                audio, sr_engine = synth(seg, ctx)
                dur = len(audio) / sr_engine + max(seg.pause, 0)
                if pieces and cur_s + dur > limit_s:
                    flush(last=False)
                pieces.append((audio, sr_engine, seg.pause))
                cur_s += dur
            done_chars += len(block.text)
            progress(2 + int(done_chars / total_chars * 93), f"Speaking: {track.name[:40]}")
        flush(last=True)
        if o.checkpoint and len(files) > before:
            checkpoint.save(jkey, tkey, [{"name": f.name, "seconds": f.seconds, "report": f.report.to_dict(), "data": f.data}
                                         for f in files[before:]])
    progress(97, "Finishing")
    if not files:
        raise ValueError("There is no readable text to turn into speech.")
    if resumed:
        spec.notes.append(f"{resumed} chapter(s) were restored from saved progress instead of being made again.")
    out = package(files, spec, std, time.perf_counter() - t0)
    if o.checkpoint:
        checkpoint.clear(jkey)                       # finished: nothing stays on disk
    return out


# ---------------------------------------------------------------- packaging
def _stamp(sec: float) -> str:
    sec = int(sec)
    return f"{sec // 3600:02d}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


def _tag(f: OutFile, idx: int, n: int, spec: JobSpec) -> bytes:
    mt = spec.meta or book.Meta()
    return id3.tag_mp3(f.data, title=f.name, artist=mt.author, album=mt.title, track=f"{idx}/{n}", year=mt.year,
                       publisher=mt.publisher, comment="Created with Vocalis", cover=spec.cover, cover_mime=spec.cover_mime)


def build_master(files: list[OutFile], spec: JobSpec, std: Standard):
    """One continuous file with bookmarks (ID3 chapters). Returns (OutFile|None, note)."""
    o = spec.opts
    chosen = [f for f in files if f.name != "Preview" and f.pcm is not None]
    if len(chosen) < 2:
        return None, "Master file skipped: fewer than two chapter files."
    sr = std.sample_rate
    if sum(len(f.pcm) for f in chosen) / sr > MASTER_MAX_SECONDS:
        return None, "Master file skipped: the book is longer than 2 hours (memory limit). Use the chapter files."
    head, end_pad, keep = int(std.start_silence_target * sr), int(std.end_silence_target * sr), int(1.5 * sr)
    parts, marks, t = [], [], 0.0
    for i, f in enumerate(chosen):
        a = 0 if i == 0 else head
        b = len(f.pcm) if i == len(chosen) - 1 else max(a + 1, len(f.pcm) - end_pad + keep)
        seg = f.pcm[a:b]
        parts.append(seg)
        marks.append((f.name, t, t + len(seg) / sr))
        t += len(seg) / sr
    pcm = np.concatenate(parts)
    data = m.encode(pcm, o.audio_fmt, std)
    ch = 2 if o.channels == "stereo" else 1
    rep = analyze(data, std, ch, max_minutes=1e6)
    mt = spec.meta or book.Meta()
    if o.audio_fmt == "mp3":
        data = id3.tag_mp3(data, title=mt.title or "Audiobook", artist=mt.author, album=mt.title, year=mt.year,
                           publisher=mt.publisher, comment="Master file created with Vocalis", cover=spec.cover,
                           cover_mime=spec.cover_mime, chapters=marks)
    name = f"{book.safe_name(mt.title or 'Audiobook')} - Master"
    return OutFile(name, data, rep, t), ""


def qc_html(files: list[OutFile], spec: JobSpec, std: Standard) -> str:
    e = html.escape
    rows = []
    for f in files:
        mt = f.report.metrics
        fails = "; ".join(f"{c.name}: {c.message}" for c in f.report.checks if c.status == "FAIL")
        rows.append(f"<tr><td>{e(f.name)}</td><td class='{'ok' if f.report.passed else 'bad'}'>{'PASS' if f.report.passed else 'FAIL'}</td>"
                    f"<td>{mt['duration_s'] / 60:.1f} min</td><td>{mt['lufs']}</td><td>{mt['rms_db']}</td><td>{mt['true_peak_db']}</td>"
                    f"<td>{mt['noise_floor_db']}</td><td>{mt['start_silence_s']} / {mt['end_silence_s']}</td><td>{e(fails)}</td></tr>")
    ok = all(f.report.passed for f in files)
    notes = "".join(f"<li>{e(n)}</li>" for n in spec.notes)
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>Quality report</title><style>
body{{font:14px system-ui,sans-serif;margin:24px;color:#1d1d1b}}table{{border-collapse:collapse;width:100%}}th,td{{border:1px solid #ddd;padding:6px 8px;text-align:left}}
.ok{{color:#1a7f45;font-weight:700}}.bad{{color:#b3261e;font-weight:700}}th{{background:#f3f2ee}}</style></head><body>
<h1>Quality-check report: <span class="{'ok' if ok else 'bad'}">{'ALL FILES PASS' if ok else 'SOME FILES FAIL'}</span></h1>
<p>Standard: {e(std.label)}. Targets: {std.sample_rate} Hz, {'mono' if spec.opts.channels == 'mono' else 'stereo'}, MP3 {std.mp3_bitrate_kbps} kbps CBR (when MP3),
true peak at most {std.tp_max:g} dBFS, noise floor at most {std.noise_floor_max:g} dB, start silence {std.start_silence_min:g}-{std.start_silence_max:g} s,
end silence {std.end_silence_min:g}-{std.end_silence_max:g} s, file length at most {std.max_file_minutes:g} min.
Loudness required: {'LUFS %g to %g' % (std.lufs_min, std.lufs_max) if std.primary == 'lufs' else 'RMS %g to %g dB' % (std.rms_min, std.rms_max)}.</p>
<table><tr><th>File</th><th>Result</th><th>Length</th><th>LUFS</th><th>RMS dB</th><th>True peak dBFS</th><th>Noise floor dB</th><th>Silence start / end (s)</th><th>Problems</th></tr>
{''.join(rows)}</table>{'<h3>Notes</h3><ul>' + notes + '</ul>' if notes else ''}
<p style="color:#777">Made with Vocalis. A passing technical check does not guarantee a platform will accept synthetic narration: check the platform's current policy.</p></body></html>"""


def summary_text(files: list[OutFile], notes: list) -> str:
    lines = ["Vocalis report", "=" * 14, ""]
    for f in files:
        mt = f.report.metrics
        lines.append(f"{'PASS' if f.report.passed else 'FAIL'}  {f.name}  |  {mt['duration_s'] / 60:.1f} min  LUFS {mt['lufs']}  "
                     f"RMS {mt['rms_db']} dB  true peak {mt['true_peak_db']} dBFS")
        lines += [f"        - {c.name}: {c.message}" for c in f.report.checks if c.status == "FAIL"]
    rms = [f.report.metrics["rms_db"] for f in files]
    if len(rms) > 1:
        spread = max(rms) - min(rms)
        lines += ["", f"Level consistency across files: RMS spread {spread:.2f} dB ({'OK' if spread <= 1.5 else 'CHECK: files differ in level'})"]
    lines += [""] + [f"Note: {n}" for n in notes]
    return "\n".join(lines) + "\n"


def package(files: list[OutFile], spec: JobSpec, std: Standard, run_s: float) -> Output:
    o = spec.opts
    ext = o.audio_fmt
    total = round(sum(f.seconds for f in files), 1)
    if o.fmt == "lpf":
        mt = spec.meta or book.Meta()
        tracks = [(f.name, _tag(f, i, len(files), spec), f.seconds) for i, f in enumerate(files, 1)]
        lang = get_registry().voice(o.voice).language
        data = lpf.build(tracks, title=mt.title or spec.single_name.replace("_", " "), author=mt.author, narrator=mt.narrator,
                         publisher=mt.publisher, language=lang, cover=spec.cover, cover_mime=spec.cover_mime)
        spec.notes.append("LPF package made with Vocalis from MP3 audio. Some AI-narration platforms accept only an LPF issued by their own "
                          "approved provider, so check the platform's rules. Choose MP3 to get the quality-check report files.")
        return Output(data, f"{book.safe_name(mt.title or spec.single_name)}.lpf", "application/lpf+zip", files, total,
                      round(run_s, 2), bool(spec.translate_from), spec.notes)
    tag = ext == "mp3" and spec.audiobook
    if len(files) == 1 and not spec.audiobook:
        f = files[0]
        return Output(f.data, f"{spec.single_name}.{ext}", m.CONTENT_TYPES[ext], files, total, round(run_s, 2),
                      bool(spec.translate_from), spec.notes)
    extras: list[str] = []
    master = None
    if o.master and spec.audiobook:
        master, note = build_master(files, spec, std)
        if note:
            spec.notes.append(note)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
        for i, f in enumerate(files, 1):
            z.writestr(f"{f.name}.{ext}", _tag(f, i, len(files), spec) if tag else f.data)
        if master:
            z.writestr(f"{master.name}.{ext}", master.data)
            extras.append(f"{master.name}.{ext}")
        if spec.audiobook:
            t, lines = 0.0, []
            for f in files:
                lines.append(f"{_stamp(t)}  {f.name}")
                t += f.seconds
            z.writestr("Bookmarks.txt", "Chapter start times if the files are played one after another\n\n" + "\n".join(lines) + "\n")
            mt = spec.meta or book.Meta()
            z.writestr("metadata.json", json.dumps({"title": mt.title, "author": mt.author, "narrator": mt.narrator,
                                                    "publisher": mt.publisher, "year": mt.year, "format": ext,
                                                    "files": [{"name": f.name, "seconds": round(f.seconds, 1)} for f in files]},
                                                   ensure_ascii=False, indent=2))
            z.writestr("QC_report.html", qc_html(files, spec, std))
            extras += ["Bookmarks.txt", "metadata.json", "QC_report.html"]
        z.writestr("_report.txt", summary_text(files, spec.notes))
    zname = "vocalis_audiobook.zip" if spec.audiobook else "vocalis_audio_parts.zip"
    return Output(buf.getvalue(), zname, "application/zip", files, total, round(run_s, 2), bool(spec.translate_from), spec.notes, extras)


# ---------------------------------------------------------------- building a job
def plain_spec(blocks: list[Block], opts: Options, std: Standard, translate_from=None, preview=False) -> JobSpec:
    bl = [Block("sub" if b.kind.startswith("h") else "p", b.text, b.speaker) for b in blocks]
    return JobSpec([book.Track("vocalis_audio", bl)], opts, std, translate_from, False, [], preview=preview)


def make_spec(blocks: list[Block], opts: Options, meta: "book.Meta | None", audiobook: bool, preview: bool = False,
              apply_translation: bool = True, cover: bytes | None = None) -> JobSpec:
    """Shared by the app, the command line and tests. Raises ValueError with a friendly message when it cannot proceed."""
    from .documents import blocks_to_text
    from .standards import get_standard

    reg = get_registry()
    if opts.voice not in reg.voices:
        raise ValueError("Please choose a voice from the list.")
    voice = reg.voice(opts.voice)
    std = get_standard(opts.profile)
    if not opts.keep_citations:
        blocks = strip_citations(blocks)
    blocks = [Block(b.kind, clean_text(b.text), b.speaker) for b in blocks if clean_text(b.text)]
    if opts.dialogue:
        blocks, found = dialogue.parse(blocks)
    if not blocks:
        raise ValueError("Type or paste some text, or choose a file.")
    plain = markup.strip_markup(blocks_to_text(blocks))
    src = tr.plan(plain, voice.language, opts.translate) if apply_translation else None
    text_lang = src or tr.base(voice.language)
    cover_mime = "image/png" if cover and cover[:4] == b"\x89PNG" else "image/jpeg"
    if audiobook:
        meta = meta or book.Meta()
        sections, detected = book.build_sections(blocks)
        if not meta.title:
            meta.title = detected
        tracks, notes = book.build_tracks(sections, meta, text_lang)
        if not tracks:
            raise ValueError("No chapters or text were found to build an audiobook from.")
        return JobSpec(tracks, opts, std, src, True, notes, meta=meta, cover=cover, cover_mime=cover_mime)
    return plain_spec(blocks, opts, std, src, preview)
