"""Read files into structured blocks (headings and paragraphs). In memory only; nothing touches disk.
Supports TXT, MD, DOCX (heading styles + tables), editable PDF, EPUB."""
import io
import re
import zipfile
from collections import Counter
from dataclasses import dataclass
from html.parser import HTMLParser
from xml.etree import ElementTree as ET

MAX_UNZIPPED = 200 * 1024 * 1024   # zip-bomb guard for .docx / .epub
MAX_PDF_PAGES = 2000
SUPPORTED = ("txt", "md", "docx", "pdf", "epub", "html", "htm", "odt", "png", "jpg", "jpeg", "tif", "tiff", "bmp")
IMAGE_TYPES = ("png", "jpg", "jpeg", "tif", "tiff", "bmp")


class ExtractError(ValueError):
    """Message is safe to show to the user."""


@dataclass
class Block:
    kind: str      # title | h1 | h2 | h3 | p
    text: str
    speaker: str = ""


def file_kind(filename: str) -> str:
    return filename.rsplit(".", 1)[-1].lower() if "." in filename else ""


# ---------------- chapter-heading recognition (shared) ----------------
WORDS = {w: i + 1 for i, w in enumerate("one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
                                          "sixteen seventeen eighteen nineteen twenty".split())}
CH_RE = re.compile(r"^\s*(?:chapter|chap\.?|ch\.?|chapitre|kapitel|cap[ií]tulo|capitolo|अध्याय|पाठ)\s*"
                   r"(?P<num>\d+|[ivxlcdm]+|[a-z]+)\b\s*[:.\-\u2013\u2014)]?\s*(?P<name>.*)$", re.I)
KEYWORDS = {
    "preface": "preface", "प्रस्तावना": "preface", "préface": "preface", "vorwort": "preface", "prefacio": "preface", "prefazione": "preface",
    "foreword": "front", "introduction": "front", "prologue": "front", "dedication": "front", "acknowledgements": "front",
    "acknowledgments": "front", "भूमिका": "front", "आभार": "front",
    "contents": "toc", "table of contents": "toc", "विषय सूची": "toc", "विषय-सूची": "toc", "table des matières": "toc",
    "inhaltsverzeichnis": "toc", "índice": "toc", "indice": "toc",
    "epilogue": "back", "afterword": "back", "about the author": "back", "glossary": "back", "appendix": "back",
}


def roman_to_int(s: str) -> int | None:
    vals = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100, "d": 500, "m": 1000}
    s = s.lower()
    if not s or any(c not in vals for c in s):
        return None
    total = 0
    for a, b in zip(s, s[1:] + " "):
        total += -vals[a] if b in vals and vals[b] > vals[a] else vals[a]
    return total


def parse_chapter_title(line: str):
    """'Chapter 3: Memory' -> (3, 'Memory'); returns None if the line is not a chapter heading."""
    m = CH_RE.match(line.strip())
    if not m:
        return None
    tok = m.group("num").lower()
    n = int(tok) if tok.isdigit() else WORDS.get(tok) or roman_to_int(tok)
    if n is None:
        return None
    return n, m.group("name").strip(" .:-\u2013\u2014")


def keyword_kind(line: str) -> str | None:
    return KEYWORDS.get(line.strip().strip(":.").lower())


def looks_like_heading(line: str) -> bool:
    return bool(parse_chapter_title(line) or keyword_kind(line))


# ---------------- plain text / markdown ----------------
def _text_blocks(text: str, markdown: bool = False, line_mode: bool = False) -> list[Block]:
    """line_mode: every line is its own paragraph (scripts, dialogue, podcasts)."""
    blocks, para = [], []

    def flush():
        if para:
            blocks.append(Block("p", " ".join(para).strip()))
            para.clear()

    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    for i, raw in enumerate(lines):
        line = raw.strip()
        if not line:
            flush()
            continue
        md = re.match(r"^(#{1,3})\s+(.*)$", line) if markdown or line.startswith("#") else None
        if md:
            flush()
            blocks.append(Block(f"h{len(md.group(1))}", md.group(2).strip()))
        elif looks_like_heading(line) and len(line) < 120:
            flush()
            blocks.append(Block("h1", line))
        elif line_mode:
            blocks.append(Block("p", line))
        else:
            para.append(line)
    flush()
    return blocks


# ---------------- DOCX ----------------
def _docx_blocks(data: bytes) -> list[Block]:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if sum(i.file_size for i in z.infolist()) > MAX_UNZIPPED:
                raise ExtractError("That document is unusually large when unpacked, so it was refused.")
    except zipfile.BadZipFile as e:
        raise ExtractError("That is not a valid .docx file (or it is password-protected).") from e
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    doc = Document(io.BytesIO(data))
    out: list[Block] = []
    for child in doc.element.body.iterchildren():      # keeps paragraphs and tables in reading order
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            para = Paragraph(child, doc)
            t = para.text.strip()
            if not t:
                continue
            style = (para.style.name if para.style is not None else "") or ""
            m = re.match(r"heading\s*(\d)", style, re.I)
            if style.lower() == "title":
                out.append(Block("title", t))
            elif m:
                out.append(Block(f"h{min(int(m.group(1)), 3)}", t))
            elif looks_like_heading(t) and len(t) < 120:
                out.append(Block("h1", t))
            else:
                out.append(Block("p", t))
        elif tag == "tbl":
            for row in Table(child, doc).rows:
                cells = []
                for c in row.cells:
                    t = c.text.strip()
                    if t and (not cells or cells[-1] != t):   # merged cells repeat their text
                        cells.append(t)
                if cells:
                    out.append(Block("p", ". ".join(cells) + "."))
    return out


# ---------------- EPUB ----------------
class _Html(HTMLParser):
    BLOCK = {"p", "div", "li", "blockquote", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "section", "article", "br"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks: list[Block] = []
        self.buf: list[str] = []
        self.cur = "p"
        self.skip = 0
        self.title = ""
        self._in_title = False

    def flush(self):
        t = re.sub(r"\s+", " ", "".join(self.buf)).strip()
        self.buf.clear()
        if t:
            self.blocks.append(Block(self.cur, t))
        self.cur = "p"

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "head"):
            self.skip += 1
            if tag == "head":
                pass
        if tag == "title":
            self._in_title = True
        if tag in self.BLOCK:
            self.flush()
            if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
                self.cur = f"h{min(int(tag[1]), 3)}"

    def handle_endtag(self, tag):
        if tag in ("script", "style", "head"):
            self.skip = max(0, self.skip - 1)
        if tag == "title":
            self._in_title = False
        if tag in self.BLOCK:
            self.flush()

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif not self.skip:
            self.buf.append(data)


def _epub_blocks(data: bytes) -> list[Block]:
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        if sum(i.file_size for i in z.infolist()) > MAX_UNZIPPED:
            raise ExtractError("That EPUB is unusually large when unpacked, so it was refused.")
        root = ET.fromstring(z.read("META-INF/container.xml"))
        opf_path = root.find(".//{*}rootfile").attrib["full-path"]
        opf = ET.fromstring(z.read(opf_path))
    except ExtractError:
        raise
    except Exception as e:
        raise ExtractError("That does not look like a valid EPUB file.") from e
    base = opf_path.rsplit("/", 1)[0] + "/" if "/" in opf_path else ""
    manifest = {i.attrib["id"]: i.attrib for i in opf.findall(".//{*}manifest/{*}item")}
    out: list[Block] = []
    for ref in opf.findall(".//{*}spine/{*}itemref"):
        item = manifest.get(ref.attrib.get("idref", ""))
        if not item or "html" not in item.get("media-type", "") or "nav" in item.get("properties", ""):
            continue
        try:
            raw = z.read((base + item["href"]).replace("%20", " ")).decode("utf-8", "replace")
        except KeyError:
            continue
        p = _Html()
        p.feed(raw)
        p.flush()
        blocks = p.blocks
        if blocks and not any(b.kind.startswith("h") for b in blocks) and p.title.strip():
            t = p.title.strip()
            if looks_like_heading(t) or len(blocks) > 3:     # an HTML file with a real title = a section
                blocks.insert(0, Block("h1", t))
        out += blocks
    if not out:
        raise ExtractError("No readable text was found in that EPUB.")
    return out


# ---------------- HTML / ODT ----------------
def _html_blocks(data: bytes) -> list[Block]:
    raw = data.decode("utf-8", "replace")
    p = _Html()
    p.feed(raw)
    p.flush()
    if not p.blocks:
        raise ExtractError("No readable text was found in that web page.")
    return p.blocks


def _odt_blocks(data: bytes) -> list[Block]:
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        if sum(i.file_size for i in z.infolist()) > MAX_UNZIPPED:
            raise ExtractError("That document is unusually large when unpacked, so it was refused.")
        root = ET.fromstring(z.read("content.xml"))
    except ExtractError:
        raise
    except Exception as e:
        raise ExtractError("That is not a valid .odt file.") from e
    out: list[Block] = []
    for el in root.iter():
        tag = el.tag.rsplit("}", 1)[-1]
        if tag in ("h", "p"):
            t = re.sub(r"\s+", " ", "".join(el.itertext())).strip()
            if not t:
                continue
            if tag == "h":
                lvl = int(next((v for k, v in el.attrib.items() if k.endswith("outline-level")), "1") or 1)
                out.append(Block(f"h{min(lvl, 3)}", t))
            else:
                out.append(Block("h1" if looks_like_heading(t) and len(t) < 120 else "p", t))
    if not out:
        raise ExtractError("No readable text was found in that document.")
    return out


# ---------------- PDF ----------------
_PAGE_NUM = re.compile(r"^\s*(?:page\s*)?(?:\d{1,4}|[ivxlcdm]{1,7})(?:\s*(?:of|/)\s*\d{1,4})?\s*$|^\s*[-\u2013\u2014]\s*\d{1,4}\s*[-\u2013\u2014]\s*$", re.I)


def clean_pdf_pages(pages: list[str]) -> list[list[str]]:
    """Drop page numbers and running headers/footers (short lines repeated on many pages)."""
    split = [[l.rstrip() for l in p.splitlines()] for p in pages]
    n = len(split)
    counts: Counter = Counter()
    for lines in split:
        body = [l.strip() for l in lines if l.strip()]
        edge = body[:2] + body[-2:] if len(body) > 6 else []      # only the top/bottom 2 lines; short pages are left alone
        for l in set(re.sub(r"\d+", "#", x) for x in edge):
            counts[l] += 1
    repeated = {l for l, c in counts.items() if n >= 3 and c >= max(3, int(n * 0.4)) and len(l) < 100}
    out = []
    for lines in split:
        keep = []
        for l in lines:
            s = l.strip()
            if s and (_PAGE_NUM.match(s) or re.sub(r"\d+", "#", s) in repeated):
                continue
            keep.append(l)
        out.append(keep)
    return out


def _pdf_blocks(data: bytes, ocr_lang: str = "eng") -> list[Block]:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    if reader.is_encrypted:
        raise ExtractError("That PDF is password-protected.")
    if len(reader.pages) > MAX_PDF_PAGES:
        raise ExtractError(f"That PDF has more than {MAX_PDF_PAGES} pages.")
    pages = [(p.extract_text() or "") for p in reader.pages]
    if not "".join(pages).strip():                         # a scan: no text layer, so read the pictures
        from . import ocr
        try:
            text = ocr.ocr_pdf(data, ocr_lang)
        except ocr.OcrError as e:
            raise ExtractError(str(e))
        if not text.strip():
            raise ExtractError("OCR could not find any text in that PDF.")
        return _text_blocks(re.sub(r"(\w)-\n(\w)", r"\1\2", text))
    text = "\n".join("\n".join(lines) for lines in clean_pdf_pages(pages))
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)          # re-join words hyphenated at line ends
    return _text_blocks(text)


# ---------------- public API ----------------
def extract_blocks(filename: str, data: bytes, line_mode: bool = False, ocr_lang: str = "eng") -> list[Block]:
    ext = file_kind(filename)
    if ext not in SUPPORTED:
        raise ExtractError(f"Unsupported file type. Use one of: {', '.join('.' + e for e in SUPPORTED)}.")
    try:
        if ext in ("txt", "md"):
            for enc in ("utf-8-sig", "utf-16", "cp1252", "latin-1"):
                try:
                    return _text_blocks(data.decode(enc), markdown=(ext == "md"), line_mode=line_mode)
                except UnicodeDecodeError:
                    continue
        if ext == "docx":
            return _docx_blocks(data)
        if ext == "epub":
            return _epub_blocks(data)
        if ext == "pdf":
            return _pdf_blocks(data, ocr_lang)
        if ext in ("html", "htm"):
            return _html_blocks(data)
        if ext == "odt":
            return _odt_blocks(data)
        if ext in IMAGE_TYPES:
            from . import ocr
            try:
                text = ocr.ocr_image(data, ocr_lang)
            except ocr.OcrError as e:
                raise ExtractError(str(e))
            if not text.strip():
                raise ExtractError("OCR could not find any text in that image.")
            return _text_blocks(text)
    except ExtractError:
        raise
    except Exception as e:
        raise ExtractError("We could not read that file. Check that it is not corrupted or password-protected.") from e
    raise ExtractError("We could not read that file.")


def text_to_blocks(text: str, line_mode: bool = False) -> list[Block]:
    """For typed / pasted text."""
    return _text_blocks(text, line_mode=line_mode)


CITATION_RE = re.compile(r"\s?\[(?:\d{1,3}(?:[,\u2013\-]\s?\d{1,3})*|[a-z])\]|[\u00b9\u00b2\u00b3\u2070-\u2079]+")


def strip_citations(blocks: list[Block]) -> list[Block]:
    """Remove [12] / [a] reference markers and superscript footnote numbers."""
    return [Block(b.kind, CITATION_RE.sub("", b.text).strip(), b.speaker) for b in blocks if CITATION_RE.sub("", b.text).strip()]


def blocks_to_text(blocks: list[Block]) -> str:
    return "\n\n".join(b.text for b in blocks)


def extract_text(filename: str, data: bytes) -> str:
    return blocks_to_text(extract_blocks(filename, data))
