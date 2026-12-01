"""Audiobook structure: find chapters, then build the numbered file list
Preview, Opening Credits, Preface, Table of Content, Chapter 1_ Name ..., Closing Credits."""
import re
from dataclasses import dataclass, field

from .documents import Block, keyword_kind, parse_chapter_title

CHAPTER_WORD = {"en": "Chapter", "hi": "अध्याय", "fr": "Chapitre", "de": "Kapitel", "es": "Capítulo", "it": "Capitolo", "pt": "Capítulo"}
TOC_WORD = {"en": "Table of Contents", "hi": "विषय सूची", "fr": "Table des matières", "de": "Inhaltsverzeichnis",
            "es": "Índice", "it": "Indice", "pt": "Índice"}
# written by, narrated by, "this was", copyright
CREDIT_WORDS = {"en": ("Written by", "Narrated by", "This was", "Copyright"), "hi": ("लेखक", "स्वर", "यह थी", "सर्वाधिकार सुरक्षित"),
                "fr": ("Écrit par", "Narré par", "C'était", "Droits d'auteur"), "de": ("Geschrieben von", "Gesprochen von", "Das war", "Urheberrecht"),
                "es": ("Escrito por", "Narrado por", "Esto fue", "Derechos de autor"), "it": ("Scritto da", "Narrato da", "Questo era", "Diritti d'autore"),
                "pt": ("Escrito por", "Narrado por", "Este foi", "Direitos de autor")}


@dataclass
class Meta:
    title: str = ""
    author: str = ""
    narrator: str = ""
    publisher: str = ""
    year: str = ""
    opening_text: str = ""        # if set, replaces the generated opening credits
    closing_text: str = ""
    include_preview: bool = True
    include_credits: bool = True
    include_toc: bool = True
    preview_words: int = 150


@dataclass
class Section:
    kind: str                     # preface | front | toc | back | chapter
    title: str
    number: int | None = None
    name: str = ""
    blocks: list[Block] = field(default_factory=list)


@dataclass
class Track:
    name: str                     # file name without extension
    blocks: list[Block]           # kinds: title (spoken heading), sub (sub-heading), p (paragraph)


def safe_name(s: str, limit: int = 90) -> str:
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", s).strip(" .")
    return re.sub(r"\s+", " ", s)[:limit].strip() or "Untitled"


def build_sections(blocks: list[Block]) -> tuple[list[Section], str]:
    """Group blocks into sections. Returns (sections, detected_book_title)."""
    book_title = next((b.text for b in blocks if b.kind == "title"), "")
    blocks = [b for b in blocks if b.kind != "title"]
    levels = [int(b.kind[1]) for b in blocks if b.kind.startswith("h")]
    if not levels:
        return [Section("chapter", "", 1, "", blocks)], book_title
    top = min(levels)
    secs: list[Section] = []
    cur: Section | None = None
    count = 0
    for b in blocks:
        if b.kind == f"h{top}":
            kw = keyword_kind(b.text)
            pc = parse_chapter_title(b.text)
            if pc:
                cur = Section("chapter", b.text, pc[0], pc[1])
                count = pc[0]
            elif kw:
                cur = Section(kw, b.text, None, b.text)
            else:
                count += 1
                cur = Section("chapter", b.text, count, b.text)
            secs.append(cur)
        elif b.kind.startswith("h"):
            if cur is None:
                cur = Section("front", "Front Matter", None, "Front Matter")
                secs.append(cur)
            cur.blocks.append(Block("sub", b.text))
        else:
            if cur is None:
                cur = Section("front", "Front Matter", None, "Front Matter")
                secs.append(cur)
            cur.blocks.append(b)
    return [s for s in secs if s.blocks or s.kind == "toc"], book_title


def _lang(code: str) -> str:
    return code.split("-")[0].lower()


def spoken_title(sec: Section, lang: str) -> str:
    if sec.kind == "chapter" and sec.number is not None:
        word = CHAPTER_WORD.get(lang, "Chapter")
        return f"{word} {sec.number}. {sec.name}".strip() if sec.name else f"{word} {sec.number}."
    return sec.title or sec.name


def file_name(sec: Section) -> str:
    if sec.kind == "chapter" and sec.number is not None:
        return safe_name(f"Chapter {sec.number}_ {sec.name}" if sec.name else f"Chapter {sec.number}")
    return safe_name(sec.title or sec.name)


def credits_text(meta: Meta, lang: str, closing: bool) -> str:
    custom = meta.closing_text if closing else meta.opening_text
    if custom.strip():
        return custom.strip()
    w = CREDIT_WORDS.get(lang)
    if w is None or not (meta.title or meta.author):
        return ""
    wb, nb, this_was, copyr = w
    parts = []
    if closing:
        parts.append(f"{this_was} {meta.title}." if meta.title else "")
    elif meta.title:
        parts.append(f"{meta.title}.")
    if meta.author:
        parts.append(f"{wb} {meta.author}.")
    if meta.narrator:
        parts.append(f"{nb} {meta.narrator}.")
    if not closing and (meta.publisher or meta.year):
        parts.append(f"{copyr} {meta.year} {meta.publisher}.".replace("  ", " "))
    return " ".join(p for p in parts if p).strip()


def build_tracks(sections: list[Section], meta: Meta, voice_language: str) -> tuple[list[Track], list[str]]:
    lang = _lang(voice_language)
    notes: list[str] = []
    chapters = [s for s in sections if s.kind == "chapter"]
    pre_idx = next((i for i, s in enumerate(sections) if s.kind == "chapter"), len(sections))
    tracks: list[Track] = []

    if meta.include_preview and chapters:
        words, out = meta.preview_words, []
        for b in chapters[0].blocks:
            if b.kind == "p":
                out.append(b.text)
                if sum(len(t.split()) for t in out) >= words:
                    break
        text = " ".join(" ".join(out).split()[:words])
        if text:
            tracks.append(Track("Preview", [Block("p", text)]))
    if meta.include_credits:
        t = credits_text(meta, lang, closing=False)
        if t:
            tracks.append(Track("Opening Credits", [Block("p", t)]))
        elif meta.title or meta.author:
            notes.append("Opening/Closing Credits were skipped: no built-in wording for this language. Type your own credits text.")

    def sec_track(sec: Section) -> Track:
        blocks = [Block("title", spoken_title(sec, lang))] if (sec.title or sec.number is not None) else []
        return Track(file_name(sec), blocks + [b for b in sec.blocks])

    for s in sections[:pre_idx]:                      # front matter, in order (Preface first by convention)
        if s.kind == "toc":
            continue
        tracks.append(sec_track(s))
    if meta.include_toc and len(chapters) >= 2:
        word = TOC_WORD.get(lang, "Table of Contents")
        items = [Block("p", spoken_title(c, lang) if c.name else spoken_title(c, lang).rstrip(".") + ".") for c in chapters]
        tracks.append(Track("Table of Content", [Block("title", word)] + items))
    for s in sections[pre_idx:]:
        if s.kind == "toc":
            continue
        tracks.append(sec_track(s))
    if meta.include_credits:
        t = credits_text(meta, lang, closing=True)
        if t:
            tracks.append(Track("Closing Credits", [Block("p", t)]))
    # unique names (two sections with the same title)
    seen: dict[str, int] = {}
    for t in tracks:
        seen[t.name] = seen.get(t.name, 0) + 1
        if seen[t.name] > 1:
            t.name = f"{t.name} ({seen[t.name]})"
    return tracks, notes
