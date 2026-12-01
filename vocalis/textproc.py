"""Text cleaning, sentence chunking (English + Indian scripts) and script detection."""
import re

# . ! ? … danda(।) double danda(॥) Arabic/Urdu question mark and full stop, CJK stops
_SPLIT = re.compile(r"(?<=[.!?\u2026\u0964\u0965\u061f\u06d4\u3002\uff01\uff1f])\s+")

SCRIPTS = [  # (name, unicode start, end, suggested language code)
    ("Devanagari", 0x0900, 0x097F, "hi-IN"),
    ("Bengali", 0x0980, 0x09FF, "bn-IN"),
    ("Gurmukhi", 0x0A00, 0x0A7F, "pa-IN"),
    ("Gujarati", 0x0A80, 0x0AFF, "gu-IN"),
    ("Odia", 0x0B00, 0x0B7F, "or-IN"),
    ("Tamil", 0x0B80, 0x0BFF, "ta-IN"),
    ("Telugu", 0x0C00, 0x0C7F, "te-IN"),
    ("Kannada", 0x0C80, 0x0CFF, "kn-IN"),
    ("Malayalam", 0x0D00, 0x0D7F, "ml-IN"),
    ("Arabic", 0x0600, 0x06FF, "ur-IN"),
]


def clean_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\u200b\ufeff]", "", text)  # control + zero-width junk
    text = re.sub(r"[ \t\u00a0]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def detect_language(text: str) -> str | None:
    """Suggest a language code from the dominant non-Latin script. None = Latin/unknown."""
    counts: dict[str, int] = {}
    for ch in text[:5000]:
        o = ord(ch)
        for _, lo, hi, code in SCRIPTS:
            if lo <= o <= hi:
                counts[code] = counts.get(code, 0) + 1
                break
    if not counts:
        return None
    best = max(counts, key=counts.get)
    letters = sum(1 for c in text[:5000] if c.isalpha())
    return best if letters and counts[best] / letters > 0.3 else None


def chunk_text(text: str, max_chars: int = 450) -> list[str]:
    """Split on sentence ends into pieces <= max_chars (very long sentences split on spaces)."""
    sentences: list[str] = []
    for para in re.split(r"\n\s*\n", text):
        for s in _SPLIT.split(para.replace("\n", " ").strip()):
            while len(s) > max_chars:
                cut = s.rfind(" ", 0, max_chars)
                cut = cut if cut > 0 else max_chars
                sentences.append(s[:cut].strip())
                s = s[cut:].strip()
            if s:
                sentences.append(s)
    chunks, cur = [], ""
    for s in sentences:
        if cur and len(cur) + 1 + len(s) > max_chars:
            chunks.append(cur)
            cur = s
        else:
            cur = f"{cur} {s}".strip()
    if cur:
        chunks.append(cur)
    # drop chunks with nothing speakable (only punctuation / symbols)
    return [c for c in chunks if any(ch.isalnum() for ch in c)]
