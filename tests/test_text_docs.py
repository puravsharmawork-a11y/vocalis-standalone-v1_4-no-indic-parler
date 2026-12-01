import io

import pytest
from docx import Document

from vocalis import documents
from vocalis.textproc import chunk_text, clean_text, detect_language


def test_chunk_hindi_danda():
    t = "यह पहला वाक्य है। यह दूसरा वाक्य है। यह तीसरा है।"
    assert chunk_text(t, 25) == ["यह पहला वाक्य है।", "यह दूसरा वाक्य है।", "यह तीसरा है।"]


def test_chunk_long_sentence_and_junk():
    assert all(len(c) <= 50 for c in chunk_text("word " * 200, 50))
    assert chunk_text("... --- !!!") == []


def test_clean_and_detect():
    assert clean_text("a\x00b\u200b  c\r\n\r\n\r\n\r\nd") == "ab c\n\nd"
    assert detect_language("नमस्ते दोस्तों") == "hi-IN"
    assert detect_language("தமிழ் மொழி") == "ta-IN"
    assert detect_language("plain english") is None


def _docx(with_table=True):
    d = Document()
    d.add_paragraph("Chapter three")
    if with_table:
        t = d.add_table(rows=1, cols=2)
        t.rows[0].cells[0].text, t.rows[0].cells[1].text = "Name", "Value"
    d.add_paragraph("After the table")
    b = io.BytesIO(); d.save(b); return b.getvalue()


def test_docx_keeps_order_and_tables():
    txt = documents.extract_text("x.docx", _docx())
    assert txt.index("Chapter") < txt.index("Name. Value.") < txt.index("After")


def test_bad_files():
    with pytest.raises(documents.ExtractError):
        documents.extract_text("x.docx", b"not a zip")
    with pytest.raises(documents.ExtractError):
        documents.extract_text("x.exe", b"abc")
    with pytest.raises(documents.ExtractError):
        documents.extract_text("x.pdf", b"%PDF-broken")
    assert "héllo" in documents.extract_text("x.txt", "héllo".encode("cp1252"))
