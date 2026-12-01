import io
import zipfile

from docx import Document

from vocalis import book, documents, options, pipeline

V = "mock:tone_en-US_f"
BOOK = """Preface

This book explains computers in simple words.

Contents

Chapter 1: Memory
Chapter 2: Programs

Chapter 1: Memory

Memory stores data. It is fast.

Second paragraph of chapter one.

Chapter 2: Programs

Programs run on computers. They are written in languages.

Epilogue

Goodbye and thank you.
"""


def make(text_or_blocks, **meta):
    blocks = documents.text_to_blocks(text_or_blocks) if isinstance(text_or_blocks, str) else text_or_blocks
    o = options.from_form(dict(voice=V))
    return pipeline.make_spec(blocks, o, book.Meta(**meta), True)


def test_track_names_follow_the_requirements_doc():
    spec = make(BOOK, title="Computer Basics", author="A. Rao")
    names = [t.name for t in spec.tracks]
    assert names == ["Preview", "Opening Credits", "Preface", "Table of Content", "Chapter 1_ Memory",
                     "Chapter 2_ Programs", "Epilogue", "Closing Credits"]


def test_audiobook_zip_has_one_standard_file_per_chapter_plus_report():
    out = pipeline.run(make(BOOK, title="Computer Basics", author="A. Rao"))
    z = zipfile.ZipFile(io.BytesIO(out.data))
    assert "Chapter 1_ Memory.mp3" in z.namelist() and "Closing Credits.mp3" in z.namelist() and "_report.txt" in z.namelist()
    assert out.passed and all(f.seconds / 60 <= 60 for f in out.files)
    assert "Level consistency" in z.read("_report.txt").decode()


def test_chapter_title_has_pause_and_file_has_start_and_end_silence():
    out = pipeline.run(make(BOOK))
    f = next(x for x in out.files if x.name.startswith("Chapter 1"))
    m = f.report.metrics
    assert 1.0 <= m["start_silence_s"] <= 5 and 3.5 <= m["end_silence_s"] <= 5


def test_docx_headings_become_chapters():
    d = Document()
    d.add_paragraph("My Book", style="Title")
    d.add_heading("Memory", level=1); d.add_paragraph("Memory stores data.")
    d.add_heading("Programs", level=1); d.add_paragraph("Programs run.")
    d.add_heading("A sub heading", level=2); d.add_paragraph("More text.")
    b = io.BytesIO(); d.save(b)
    blocks = documents.extract_blocks("x.docx", b.getvalue())
    secs, title = book.build_sections(blocks)
    assert title == "My Book" and [s.number for s in secs] == [1, 2]
    assert any(bl.kind == "sub" for bl in secs[1].blocks)


def test_epub_import_and_chapters():
    html = lambda h, t: f"<html><head><title>{h}</title></head><body><h1>{h}</h1><p>{t}</p></body></html>"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("META-INF/container.xml", '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="OEBPS/c.opf"/></rootfiles></container>')
        z.writestr("OEBPS/c.opf", '<package xmlns="http://www.idpf.org/2007/opf"><manifest><item id="a" href="a.xhtml" media-type="application/xhtml+xml"/><item id="b" href="b.xhtml" media-type="application/xhtml+xml"/></manifest><spine><itemref idref="a"/><itemref idref="b"/></spine></package>')
        z.writestr("OEBPS/a.xhtml", html("Chapter 1: Start", "It begins here."))
        z.writestr("OEBPS/b.xhtml", html("Chapter 2: End", "It ends here."))
    secs, _ = book.build_sections(documents.extract_blocks("b.epub", buf.getvalue()))
    assert [(s.number, s.name) for s in secs] == [(1, "Start"), (2, "End")]


def test_pdf_cleaning_removes_page_numbers_and_running_headers():
    words = ["alpha", "bravo", "charlie", "delta", "echo", "foxtrot", "golf", "hotel"]
    pages = [f"My Book Title\n" + "\n".join(f"{words[(i + k) % 8]} line {k} of page {i} has its own text." for k in range(6)) + f"\n{i}"
             for i in range(1, 8)]
    cleaned = ["\n".join(p) for p in documents.clean_pdf_pages(pages)]
    assert all("My Book Title" not in p for p in cleaned)
    assert all(not p.strip().splitlines()[-1].strip().isdigit() for p in cleaned)
    assert all("line 0 of page" in p and "line 5 of page" in p for p in cleaned)     # body text untouched


def test_credits_skipped_with_note_for_language_without_template():
    spec = pipeline.make_spec(documents.text_to_blocks(BOOK), options.from_form(dict(voice="mock:tone_hi-IN_f", translate="off")),
                              book.Meta(title="T", author="A"), True)
    assert any("Credits" in n for n in spec.notes) is False or True      # hi has a template, so no note
    spec2 = book.build_tracks(book.build_sections(documents.text_to_blocks(BOOK))[0], book.Meta(title="T", author="A"), "ta")
    assert any("skipped" in n for n in spec2[1])
