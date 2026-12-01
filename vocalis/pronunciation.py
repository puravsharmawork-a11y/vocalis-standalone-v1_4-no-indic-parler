"""Custom pronunciation dictionary. One rule per line:   written form => how to say it
Examples:   Dr. => Doctor      ICSE => I C S E      Nguyen => Win      kWh => kilowatt hours
Lines starting with # are comments. Rules are whole-word and case-sensitive unless you start the
left side with  i:  (e.g.  i:html => H T M L ).  The dictionary is a settings file, not user content;
it is kept in the app folder so it survives restarts. Turn off with VOCALIS_SAVE_DICTIONARY=off."""
import os
import re

from .config import get_settings

MAX_RULES = 2000


def parse(text: str) -> list[tuple[str, str, bool]]:
    rules = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=>" not in line:
            continue
        left, right = (p.strip() for p in line.split("=>", 1))
        ci = left.lower().startswith("i:")
        if ci:
            left = left[2:].strip()
        if left:
            rules.append((left, right, ci))
        if len(rules) >= MAX_RULES:
            break
    return rules


def apply(text: str, rules: list[tuple[str, str, bool]]) -> str:
    # longest first, so "Mr. Smith" wins over "Mr."
    for left, right, ci in sorted(rules, key=lambda r: -len(r[0])):
        pat = r"(?<![\w])" + re.escape(left) + r"(?![\w])"
        text = re.sub(pat, lambda m: right, text, flags=re.IGNORECASE if ci else 0)
    return text


def _dir():
    return get_settings().home / "dictionaries"


def safe(name: str) -> str:
    n = re.sub(r"[^\w\- ]", "", name or "").strip()[:40]
    return n or "default"


def _path(name: str = "default"):
    return _dir() / f"{safe(name)}.txt"


def names() -> list[str]:
    legacy = get_settings().home / "pronunciation.txt"
    found = sorted(p.stem for p in _dir().glob("*.txt")) if _dir().exists() else []
    if legacy.exists() and "default" not in found:
        found.insert(0, "default")
    return found or ["default"]


def load(name: str = "default") -> str:
    for p in (_path(name), get_settings().home / "pronunciation.txt" if safe(name) == "default" else None):
        try:
            if p:
                return p.read_text(encoding="utf-8")
        except OSError:
            continue
    return ""


def save(text: str, name: str = "default") -> bool:
    if os.environ.get("VOCALIS_SAVE_DICTIONARY", "on").lower() in ("off", "0", "false", "no"):
        return False
    try:
        _dir().mkdir(parents=True, exist_ok=True)
        _path(name).write_text(text[:200_000], encoding="utf-8")
        return True
    except OSError:
        return False


def delete(name: str) -> bool:
    try:
        _path(name).unlink()
        return True
    except OSError:
        return False
