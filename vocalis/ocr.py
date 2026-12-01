"""OCR for scanned PDFs and images. Needs the free Tesseract program plus `pip install pytesseract pypdfium2`
(see README). Everything happens in memory; page images are never saved."""
import importlib.util
import io
import shutil

OCR_LANG = {"en": "eng", "hi": "hin", "fr": "fra", "de": "deu", "es": "spa", "it": "ita", "pt": "por", "ta": "tam", "te": "tel",
            "bn": "ben", "gu": "guj", "kn": "kan", "ml": "mal", "mr": "mar", "pa": "pan", "or": "ori", "ur": "urd", "ar": "ara",
            "ru": "rus", "zh": "chi_sim", "ja": "jpn", "ko": "kor", "nl": "nld", "pl": "pol", "tr": "tur", "sv": "swe", "ne": "nep", "as": "asm"}
MAX_OCR_PAGES = 400


class OcrError(ValueError):
    """Message is safe to show to the user."""


def available() -> bool:
    return importlib.util.find_spec("pytesseract") is not None and shutil.which("tesseract") is not None


def _need():
    if not available():
        raise OcrError("This file needs OCR (reading text from pictures), which is not installed. Install the free Tesseract program and run "
                       "`pip install pytesseract pypdfium2` (see the README, section OCR).")


def _run(img, lang: str) -> str:
    import pytesseract
    try:
        return pytesseract.image_to_string(img, lang=lang)
    except pytesseract.TesseractError as e:
        if "load" in str(e).lower() or "language" in str(e).lower():
            raise OcrError(f"Tesseract has no language data for '{lang}'. Install the language pack (for Hindi: tesseract-ocr-hin).") from e
        raise OcrError("OCR failed on this file.") from e


def ocr_image(data: bytes, lang: str = "eng") -> str:
    _need()
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = 120_000_000
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except Exception as e:
        raise OcrError("That image could not be read.") from e
    return _run(img.convert("L"), lang)


def ocr_pdf(data: bytes, lang: str = "eng", progress=None) -> str:
    _need()
    if importlib.util.find_spec("pypdfium2") is None:
        raise OcrError("Scanned PDFs also need `pip install pypdfium2`.")
    import pypdfium2 as pdfium
    try:
        pdf = pdfium.PdfDocument(data)
    except Exception as e:
        raise OcrError("That PDF could not be opened for OCR.") from e
    n = len(pdf)
    if n > MAX_OCR_PAGES:
        raise OcrError(f"OCR is limited to {MAX_OCR_PAGES} pages per file; this PDF has {n}. Split it first.")
    out = []
    for i in range(n):
        img = pdf[i].render(scale=2.5).to_pil().convert("L")
        out.append(_run(img, lang))
    return "\n\n".join(out)
