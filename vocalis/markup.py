"""Inline controls inside the text.

1) Emotion markers (for a single sentence or the rest of a paragraph):
       [happy] What a lovely day! [sad] But it did not last. [neutral] Then it rained.
   Names: happy sad excited empathetic serious curious fearful storytelling motivational calm neutral.
2) SSML-lite (start the text with <speak>): <break time="500ms"/>  <prosody rate="slow" pitch="+2st" volume="+3dB">
   <emphasis level="strong">  <sub alias="...">  <say-as interpret-as="characters">  <phoneme alphabet="ipa" ph="...">
   <p> <s> <emotion name="sad">.   (This is a subset: it is turned into this tool's own controls, not sent to a cloud engine.)
Where an engine cannot do something (for example real emotion in Kokoro), the effect is approximated with speed, pitch and pauses."""
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass

from .options import EMOTIONS

EMOTION_RE = re.compile(r"\[(" + "|".join(k for k in EMOTIONS) + r")\]", re.I)
ALIASES = {"happiness": "happy", "sadness": "sad", "excitement": "excited", "empathy": "empathetic", "empathic": "empathetic",
           "curiosity": "curious", "fear": "fearful", "scared": "fearful", "story": "storytelling", "motivation": "motivational",
           "inspiring": "motivational", "normal": "neutral", "anger": "angry", "mad": "angry", "furious": "angry"}


@dataclass
class Run:
    text: str = ""
    emotion: str | None = None      # None = use the passage emotion
    rate: float = 1.0
    pitch: float = 0.0
    gain_db: float = 0.0
    pause_after: float | None = None   # explicit pause (from <break>)
    spell: bool = False


def has_markup(text: str) -> bool:
    return bool(EMOTION_RE.search(text)) or "<speak" in text[:200].lower()


def _norm_emotion(name: str) -> str | None:
    n = ALIASES.get(name.lower(), name.lower())
    return n if n in EMOTIONS else None


def parse_markers(text: str) -> list[Run]:
    runs, pos, cur = [], 0, None
    for m in EMOTION_RE.finditer(text):
        chunk = text[pos:m.start()].strip()
        if chunk:
            runs.append(Run(chunk, cur))
        cur = m.group(1).lower() if m.group(1).lower() != "neutral" else "neutral"
        pos = m.end()
    tail = text[pos:].strip()
    if tail:
        runs.append(Run(tail, cur))
    return runs


# ---------------- SSML-lite ----------------
def _time(s: str) -> float:
    s = (s or "").strip().lower()
    try:
        if s.endswith("ms"):
            return float(s[:-2]) / 1000
        if s.endswith("s"):
            return float(s[:-1])
        return float(s)
    except ValueError:
        return 0.5


def _rate(v: str) -> float:
    v = (v or "").strip().lower()
    named = {"x-slow": 0.6, "slow": 0.8, "medium": 1.0, "fast": 1.25, "x-fast": 1.5}
    if v in named:
        return named[v]
    try:
        if v.endswith("%"):
            f = float(v[:-1])
            return 1 + f / 100 if v[0] in "+-" else f / 100
        return float(v)
    except ValueError:
        return 1.0


def _pitch(v: str) -> float:
    v = (v or "").strip().lower()
    named = {"x-low": -4.0, "low": -2.0, "medium": 0.0, "high": 2.0, "x-high": 4.0}
    if v in named:
        return named[v]
    try:
        if v.endswith("st"):
            return float(v[:-2])
        if v.endswith("%"):
            return float(v[:-1]) * 0.12            # roughly 1 semitone per 6%, halved for safety
        if v.endswith("hz"):
            return 0.0
        return float(v)
    except ValueError:
        return 0.0


def _volume(v: str) -> float:
    v = (v or "").strip().lower()
    named = {"silent": -40, "x-soft": -9, "soft": -5, "medium": 0, "loud": 4, "x-loud": 8}
    if v in named:
        return float(named[v])
    try:
        return float(v[:-2]) if v.endswith("db") else 0.0
    except ValueError:
        return 0.0


def _spell(text: str, mode: str) -> str:
    if mode in ("characters", "spell-out", "letters"):
        return " ".join(text)
    if mode == "digits":
        return " ".join(c for c in text if c.strip())
    return text


def parse_ssml(text: str) -> list[Run]:
    t = text.strip()
    if not t.lower().startswith("<speak"):
        t = f"<speak>{t}</speak>"
    t = re.sub(r"&(?!amp;|lt;|gt;|quot;|apos;|#)", "&amp;", t)       # tolerate bare ampersands
    try:
        root = ET.fromstring(t)
    except ET.ParseError as e:
        raise ValueError(f"The SSML could not be read ({e}). Check that every tag is closed.")
    runs: list[Run] = []

    def add(txt, st):
        txt = (txt or "").strip()
        if txt:
            runs.append(Run(" ".join(txt.split()), st["emotion"], st["rate"], st["pitch"], st["gain"], None, st["spell"]))

    def walk(el, st):
        tag = el.tag.split("}")[-1].lower()
        st = dict(st)
        if tag == "prosody":
            st["rate"] *= _rate(el.get("rate", "1"))
            st["pitch"] += _pitch(el.get("pitch", "0"))
            st["gain"] += _volume(el.get("volume", "0"))
        elif tag == "emphasis":
            lvl = (el.get("level") or "moderate").lower()
            st["rate"] *= {"strong": 0.9, "moderate": 0.95, "reduced": 1.03, "none": 1.0}.get(lvl, 0.95)
            st["pitch"] += {"strong": 1.5, "moderate": 0.8, "reduced": -0.5, "none": 0}.get(lvl, 0.8)
            st["gain"] += {"strong": 3.0, "moderate": 1.5, "reduced": -1.5, "none": 0}.get(lvl, 1.5)
        elif tag in ("emotion", "express-as"):
            e = _norm_emotion(el.get("name") or el.get("style") or "")
            if e:
                st["emotion"] = e
        elif tag == "break":
            runs.append(Run("", None, pause_after=min(_time(el.get("time") or "0.5s"), 5.0)))
            return
        elif tag == "sub":
            add(el.get("alias") or "".join(el.itertext()), st)
            if el.tail:
                add(el.tail, st)
            return
        elif tag == "say-as":
            add(_spell("".join(el.itertext()).strip(), (el.get("interpret-as") or "").lower()), st)
            if el.tail:
                add(el.tail, st)
            return
        elif tag == "phoneme":
            # Kokoro understands [word](/ipa/); other engines just read the written word
            word = "".join(el.itertext()).strip()
            ph = el.get("ph")
            add(f"[{word}](/{ph}/)" if ph and (el.get("alphabet") or "ipa").lower() == "ipa" else word, st)
            if el.tail:
                add(el.tail, st)
            return
        add(el.text, st)
        for ch in el:
            walk(ch, st)
            if ch.tag.split("}")[-1].lower() not in ("sub", "say-as", "phoneme"):
                add(ch.tail, st)
        if tag in ("p", "s") and runs:
            runs[-1].pause_after = runs[-1].pause_after if runs[-1].pause_after is not None else None

    walk(root, {"emotion": None, "rate": 1.0, "pitch": 0.0, "gain": 0.0, "spell": False})
    return runs


def runs_for(text: str) -> list[Run]:
    """Turn a paragraph that may contain markers / SSML into runs. Plain text -> one run."""
    if "<speak" in text[:200].lower():
        return parse_ssml(text)
    if EMOTION_RE.search(text):
        return parse_markers(text)
    return [Run(text)]


def strip_markup(text: str) -> str:
    """Plain text for things like language detection and character counts."""
    t = EMOTION_RE.sub(" ", text)
    if "<speak" in t[:200].lower():
        try:
            return " ".join(r.text for r in parse_ssml(t))
        except ValueError:
            return re.sub(r"<[^>]+>", " ", t)
    return t
