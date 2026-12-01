"""LPF export: W3C Lightweight Packaging Format for audiobooks (a ZIP with publication.json + toc.html + audio).

HONEST NOTE: this makes a standards-shaped package from the audio Vocalis produced. Some AI-narration platforms
accept only an LPF issued by their own approved provider; a package made here is not that and is not presented as such.
Check the target platform's rules before uploading."""
import html
import io
import json
import re
import zipfile


def _iso_duration(seconds: float) -> str:
    s = max(0, int(round(seconds)))
    return f"PT{s // 3600}H{s % 3600 // 60}M{s % 60}S" if s >= 3600 else f"PT{s // 60}M{s % 60}S" if s >= 60 else f"PT{s}S"


def _slug(name: str) -> str:
    s = re.sub(r"[^\w\- ]+", "", name, flags=re.UNICODE).strip().replace(" ", "_")
    return s[:60] or "track"


def build(tracks: list[tuple[str, bytes, float]], title: str = "", author: str = "", narrator: str = "",
          publisher: str = "", language: str = "", cover: bytes | None = None, cover_mime: str = "image/jpeg") -> bytes:
    """tracks = [(chapter name, mp3 bytes, seconds)] in reading order. Returns the .lpf file bytes."""
    if not tracks:
        raise ValueError("Nothing to package.")
    title = title or "Audiobook"
    order, names = [], []
    for i, (name, data, secs) in enumerate(tracks, 1):
        fn = f"audio/{i:03d}_{_slug(name)}.mp3"
        names.append(fn)
        order.append({"type": "LinkedResource", "url": fn, "encodingFormat": "audio/mpeg",
                      "name": name, "duration": _iso_duration(secs)})
    manifest: dict = {
        "@context": ["https://schema.org", "https://www.w3.org/ns/pub-context"],
        "conformsTo": "https://www.w3.org/TR/audiobooks/",
        "type": "Audiobook",
        "name": title,
        "duration": _iso_duration(sum(t[2] for t in tracks)),
        "readingOrder": order,
        "links": [{"type": "LinkedResource", "url": "toc.html", "encodingFormat": "text/html", "rel": "contents"}],
    }
    if author:
        manifest["author"] = author
    if narrator:
        manifest["readBy"] = narrator
    if publisher:
        manifest["publisher"] = publisher
    if language:
        manifest["inLanguage"] = language.split("-")[0].lower()
    cover_name = None
    if cover:
        cover_name = "cover.png" if cover_mime == "image/png" else "cover.jpg"
        manifest["resources"] = [{"type": "LinkedResource", "url": cover_name, "encodingFormat": cover_mime, "rel": "cover"}]
    e = html.escape
    items = "".join(f'<li><a href="{e(fn)}">{e(t[0])}</a></li>' for fn, t in zip(names, tracks))
    toc = (f'<!doctype html><html lang="{e(language.split("-")[0] or "en")}"><head><meta charset="utf-8"><title>{e(title)}</title></head>'
           f'<body><nav role="doc-toc"><h1>{e(title)}</h1><ol>{items}</ol></nav></body></html>')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
        z.writestr("publication.json", json.dumps(manifest, ensure_ascii=False, indent=2))
        z.writestr("toc.html", toc)
        if cover_name:
            z.writestr(cover_name, cover)
        for fn, (_, data, _) in zip(names, tracks):
            z.writestr(fn, data)
    return buf.getvalue()
