"""Minimal ID3v2.3 writer (title, artist, album, track, year, genre, publisher, comment, cover art, chapter bookmarks).
Written by hand so no GPL tagging library is needed. Only used for MP3 output."""
import struct


def _synchsafe(n: int) -> bytes:
    return bytes([(n >> 21) & 0x7F, (n >> 14) & 0x7F, (n >> 7) & 0x7F, n & 0x7F])


def _frame(fid: str, body: bytes) -> bytes:
    return fid.encode("ascii") + struct.pack(">I", len(body)) + b"\x00\x00" + body


def _utf16(s: str) -> bytes:
    return b"\xff\xfe" + s.encode("utf-16-le")


def _text(fid: str, s: str) -> bytes:
    return _frame(fid, b"\x01" + _utf16(s))


def _comment(s: str) -> bytes:
    return _frame("COMM", b"\x01" + b"eng" + _utf16("") + b"\x00\x00" + _utf16(s))


def _apic(data: bytes, mime: str) -> bytes:
    return _frame("APIC", b"\x00" + mime.encode("ascii") + b"\x00" + b"\x03" + b"\x00" + data)


def _chap(eid: str, title: str, start_ms: int, end_ms: int) -> bytes:
    body = eid.encode("latin-1") + b"\x00" + struct.pack(">IIII", start_ms, end_ms, 0xFFFFFFFF, 0xFFFFFFFF) + _text("TIT2", title)
    return _frame("CHAP", body)


def _ctoc(ids: list[str]) -> bytes:
    body = b"toc\x00" + bytes([0x03, len(ids)]) + b"".join(i.encode("latin-1") + b"\x00" for i in ids)
    return _frame("CTOC", body)


def build_tag(title="", artist="", album="", track="", year="", genre="Audiobook", publisher="", comment="",
              cover: bytes | None = None, cover_mime: str = "image/jpeg", chapters: list | None = None) -> bytes:
    frames = b""
    for fid, val in (("TIT2", title), ("TPE1", artist), ("TALB", album), ("TRCK", track), ("TYER", year),
                     ("TCON", genre), ("TPUB", publisher)):
        if val:
            frames += _text(fid, str(val))
    if comment:
        frames += _comment(comment)
    if cover:
        frames += _apic(cover, cover_mime)
    if chapters:
        ids = [f"chp{i}" for i in range(len(chapters))]
        frames += _ctoc(ids)
        for i, (name, start_s, end_s) in enumerate(chapters):
            frames += _chap(ids[i], name, int(start_s * 1000), int(end_s * 1000))
    if not frames:
        return b""
    return b"ID3" + b"\x03\x00" + b"\x00" + _synchsafe(len(frames)) + frames


def strip_id3(data: bytes) -> bytes:
    if data[:3] == b"ID3" and len(data) > 10:
        size = (data[6] & 0x7F) << 21 | (data[7] & 0x7F) << 14 | (data[8] & 0x7F) << 7 | (data[9] & 0x7F)
        return data[10 + size:]
    return data


def tag_mp3(mp3: bytes, **kw) -> bytes:
    tag = build_tag(**kw)
    return tag + strip_id3(mp3) if tag else mp3
