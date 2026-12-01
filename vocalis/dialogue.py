"""Multi-speaker scripts and podcasts.  Write one turn per line:   Name: what they say
A turn that ends with -- (or an em dash) is cut off, and the next speaker overlaps its end (an interruption).
Lines without a name are spoken by the narrator voice."""
import re

from .documents import Block

SPEAKER_RE = re.compile(r"^\s*([^\W\d_][\w .'\-]{0,29}?)\s*:\s+(\S.*)$", re.UNICODE)
NOT_NAMES = {"note", "chapter", "part", "section", "example", "http", "https", "mailto"}


def parse(blocks: list[Block]) -> tuple[list[Block], dict[str, int]]:
    out, seen = [], {}
    for b in blocks:
        if b.kind != "p":
            out.append(b)
            continue
        m = SPEAKER_RE.match(b.text)
        if m and m.group(1).strip().lower() not in NOT_NAMES:
            name = m.group(1).strip()
            seen[name] = seen.get(name, 0) + 1
            out.append(Block("p", m.group(2).strip(), speaker=name))
        else:
            out.append(b)
    return out, seen


def split_quotes(text: str) -> list[tuple[str, bool]]:
    """-> [(text, is_quoted)]: quoted dialogue inside prose, for the optional 'dialogue voice'."""
    parts, pos = [], 0
    for m in re.finditer(r"[\u201c\"]([^\u201d\"]{2,400})[\u201d\"]", text):
        if m.start() > pos and text[pos:m.start()].strip():
            parts.append((text[pos:m.start()].strip(), False))
        parts.append((m.group(1).strip(), True))
        pos = m.end()
    if pos < len(text) and text[pos:].strip():
        parts.append((text[pos:].strip(), False))
    return parts or [(text, False)]
