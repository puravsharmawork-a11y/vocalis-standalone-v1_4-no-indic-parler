"""Audiobook cover image check. Rules come from standards.COVER (ACX-style defaults; confirm against
the platform's current page). The image is checked in memory and never saved."""
import io

from .standards import COVER


def validate(data: bytes) -> dict:
    from PIL import Image, UnidentifiedImageError

    checks = []

    def add(name, value, need, ok, msg="", warn=False):
        checks.append({"name": name, "value": value, "requirement": need,
                       "status": "PASS" if ok else ("WARN" if warn else "FAIL"), "message": "" if ok else msg})

    size_mb = len(data) / 1048576
    try:
        Image.MAX_IMAGE_PIXELS = 100_000_000                   # decompression-bomb guard
        img = Image.open(io.BytesIO(data))
        img.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ValueError("That is not a readable image (use JPEG or PNG).")
    w, h = img.size
    fmt = (img.format or "").upper()
    add("File type", fmt, " or ".join(COVER["formats"]), fmt in COVER["formats"], f"Use {' or '.join(COVER['formats'])}.")
    add("Square", f"{w} x {h} px", "width = height", w == h, "The cover must be exactly square (1:1).")
    lo, hi = COVER["min_px"], COVER["max_px"]
    add("Size in pixels", f"{min(w, h)} px", f"{lo} to {hi} px per side", lo <= min(w, h) and max(w, h) <= hi,
        f"Each side must be between {lo} and {hi} pixels.")
    add("Colour mode", img.mode, COVER["color_mode"], img.mode == COVER["color_mode"],
        "Convert to RGB (CMYK, greyscale and palette images are not accepted).")
    add("File size", f"{size_mb:.1f} MB", f"at most {COVER['max_mb']:g} MB", size_mb <= COVER["max_mb"],
        "Compress the image (JPEG quality 85-90 is usually enough).")
    dpi = img.info.get("dpi")
    if dpi:
        add("Resolution (DPI)", f"{round(dpi[0])}", f"at least {COVER['min_dpi']}", dpi[0] >= COVER["min_dpi"],
            "Low DPI tag.", warn=True)
    return {"passed": all(c["status"] != "FAIL" for c in checks), "checks": checks,
            "metrics": {"width": w, "height": h, "format": fmt, "mode": img.mode, "size_mb": round(size_mb, 2)}}
