"""Pronunciation intelligence (rule-based, no AI model): spoken forms for currency, dates, units, maths,
chemical formulas and acronyms, plus a scanner that lists the terms a voice is likely to get wrong.
English rules only: other languages are left untouched (wrong rules would be worse than none)."""
import re
from collections import Counter

ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()
MONTHS = "January February March April May June July August September October November December".split()
ORD_IRREG = {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth", "nine": "ninth", "twelve": "twelfth"}
SUPERSUB = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")


def int_to_words(n: int) -> str:
    if n < 0:
        return "minus " + int_to_words(-n)
    if n < 20:
        return ONES[n]
    if n < 100:
        return TENS[n // 10] + (f" {ONES[n % 10]}" if n % 10 else "")
    if n < 1000:
        return f"{ONES[n // 100]} hundred" + (f" {int_to_words(n % 100)}" if n % 100 else "")
    for size, name in ((10 ** 9, "billion"), (10 ** 6, "million"), (1000, "thousand")):
        if n >= size:
            rest = n % size
            return f"{int_to_words(n // size)} {name}" + (f" {int_to_words(rest)}" if rest else "")
    return str(n)


def ordinal_words(n: int) -> str:
    w = int_to_words(n)
    head, _, last = w.rpartition(" ")
    last = ORD_IRREG.get(last, last[:-1] + "ieth" if last.endswith("y") else last + "th")
    return f"{head} {last}".strip()


CURRENCY = {"$": ("dollar", "dollars", "cent", "cents"), "€": ("euro", "euros", "cent", "cents"),
            "£": ("pound", "pounds", "penny", "pence"), "₹": ("rupee", "rupees", "paisa", "paise"),
            "¥": ("yen", "yen", "sen", "sen"), "Rs": ("rupee", "rupees", "paisa", "paise"), "INR": ("rupee", "rupees", "paisa", "paise")}
CUR_RE = re.compile(r"(?<![\w])(\$|€|£|₹|¥|Rs\.?|INR)\s?(\d{1,3}(?:,\d{2,3})*(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)(?![\d])")
UNITS = {"km": ("kilometer", "kilometers"), "kg": ("kilogram", "kilograms"), "cm": ("centimeter", "centimeters"),
         "mm": ("millimeter", "millimeters"), "mg": ("milligram", "milligrams"), "ml": ("milliliter", "milliliters"),
         "GB": ("gigabyte", "gigabytes"), "MB": ("megabyte", "megabytes"), "KB": ("kilobyte", "kilobytes"),
         "kHz": ("kilohertz", "kilohertz"), "MHz": ("megahertz", "megahertz"), "Hz": ("hertz", "hertz"),
         "kW": ("kilowatt", "kilowatts"), "km/h": ("kilometer per hour", "kilometers per hour"),
         "kmph": ("kilometer per hour", "kilometers per hour"), "mph": ("mile per hour", "miles per hour"),
         "°C": ("degree Celsius", "degrees Celsius"), "°F": ("degree Fahrenheit", "degrees Fahrenheit")}
UNIT_RE = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)\s?(" + "|".join(re.escape(u) for u in sorted(UNITS, key=len, reverse=True)) + r")(?![\w])")
KEEP_WORDS = {"OK", "NASA", "NATO", "UNESCO", "UNICEF", "ISRO", "ASCII", "LASER", "RADAR", "SCUBA", "AIDS", "OPEC", "FIFA", "COVID",
              "RAM", "ROM", "LAN", "BASIC", "JPEG", "GIF", "PIN", "SIM", "USA", "UK", "UAE", "IIT", "NEET", "CBSE", "NCERT", "PERT", "WHO"}
KEEP_WORDS -= {"USA", "UK", "UAE", "IIT", "WHO"}      # these ARE read letter by letter
ROMAN = re.compile(r"^[IVXLCDM]+$")
ACRO_RE = re.compile(r"(?<![\w/@.])([A-Z]{2,6})(?![\w/@])")
ELEMENTS = set("H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi Po At Rn Fr Ra Ac Th Pa U Np Pu".split())
CHEM_OK = {"NaCl", "HCl", "NaOH", "KOH", "KCl", "MgO", "CaO", "CaCO", "NaF", "KBr", "AgCl", "CuO", "ZnO", "FeS", "MgCl", "CaCl", "NaBr"}
CHEM_TOKEN = re.compile(r"(?<![\w])((?:[A-Z][a-z]?\d*|\((?:[A-Z][a-z]?\d*)+\)\d*){2,})(?![\w])")
DATE_ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
DATE_SLASH = re.compile(r"\b(\d{1,2})[/.](\d{1,2})[/.](\d{4})\b")
MATH_HINT = re.compile(r"[=^√≤≥≠±×÷π]|\d\s[+\-*]\s\d|\b[a-z]\s?[+\-]\s?\d|\d[a-z]\b.*[=+]")


def _chem_valid(tok: str) -> bool:
    t = tok.translate(SUPERSUB)
    flat = re.sub(r"[()\d]", "", t)
    syms = re.findall(r"[A-Z][a-z]?", flat)
    if len(syms) < 2 or "".join(syms) != flat or any(s not in ELEMENTS for s in syms):
        return False
    return any(c.isdigit() for c in t) or re.sub(r"\d", "", t) in CHEM_OK


def _spell_chem(tok: str) -> str:
    out = []
    for sym, digits in re.findall(r"([A-Z][a-z]?|\(|\))(\d*)", tok.translate(SUPERSUB)):
        if sym in "()":
            out.append("open bracket" if sym == "(" else "close bracket")
        else:
            out.append(" ".join(sym.upper()))
        if digits:
            out.append(int_to_words(int(digits)))
    return " ".join(out)


def _money(m) -> str:
    sym = m.group(1).rstrip(".")
    one, many, c1, cm = CURRENCY[sym]
    num = m.group(2).replace(",", "")
    whole, _, frac = num.partition(".")
    w = int(whole or 0)
    out = f"{int_to_words(w)} {one if w == 1 else many}"
    if frac:
        cents = int((frac + "0")[:2])
        if cents:
            out += f" and {int_to_words(cents)} {c1 if cents == 1 else cm}"
    return out


def _date_iso(m) -> str:
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if not (1 <= mo <= 12 and 1 <= d <= 31):
        return m.group(0)
    return f"{MONTHS[mo - 1]} {ordinal_words(d)}, {y}"


def _date_slash(m) -> str:
    a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if a > 12 and 1 <= b <= 12 and a <= 31:
        return f"{ordinal_words(a)} of {MONTHS[b - 1]}, {y}"
    if b > 12 and 1 <= a <= 12 and b <= 31:
        return f"{MONTHS[a - 1]} {ordinal_words(b)}, {y}"
    return m.group(0)                                     # 03/04/2026 is ambiguous: leave it


def _math(t: str) -> str:
    t = re.sub(r"\b([a-zA-Z0-9]+)\^2\b", r"\1 squared", t)
    t = re.sub(r"\b([a-zA-Z0-9]+)\^3\b", r"\1 cubed", t)
    t = re.sub(r"\b([a-zA-Z0-9]+)\^(-?\w+)", r"\1 to the power \2", t)
    t = re.sub(r"(\d)([a-zA-Z])\b", r"\1 \2", t)
    for a, b in (("≤", " is less than or equal to "), ("≥", " is greater than or equal to "), ("≠", " is not equal to "),
                 ("±", " plus or minus "), ("×", " times "), ("÷", " divided by "), ("√", " square root of "), ("π", " pi "),
                 ("∞", " infinity ")):
        t = t.replace(a, b)
    t = re.sub(r"\s=\s", " equals ", t)
    t = re.sub(r"(?<=[\w)])\s\+\s(?=[\w(])", " plus ", t)
    t = re.sub(r"(?<=[\w)])\s[-−–]\s(?=[\w(])", " minus ", t)
    t = re.sub(r"(?<=[\w)])\s\*\s(?=[\w(])", " times ", t)
    t = re.sub(r"\s<\s", " is less than ", t)
    t = re.sub(r"\s>\s", " is greater than ", t)
    return re.sub(r"\s{2,}", " ", t)


def _units(m) -> str:
    n = m.group(1)
    one, many = UNITS[m.group(2)]
    return f"{n} {one if n == '1' else many}"


def _acro(m) -> str:
    w = m.group(1)
    if w in KEEP_WORDS or ROMAN.match(w):
        return w
    return " ".join(w)


# ---------------- links, e-mail addresses, silent symbols ----------------
EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")
URL_RE = re.compile(r"(?i)\b(?:https?://|www\.)[^\s<>\"']+|\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:com|org|net|edu|gov|io|in|co|ai|app|dev|info|me)\b(?:/[^\s<>\"']*)?")
URL_SYMBOLS = {":": "colon", "/": "slash", ".": "dot", "-": "dash", "_": "underscore", "?": "question mark", "=": "equals",
               "&": "and", "#": "hash", "@": "at", "%": "percent", "+": "plus", "~": "tilde", ",": "comma", ";": "semicolon"}
DIGITS = "zero one two three four five six seven eight nine".split()


def _say_token(tok: str) -> str:
    """Letters read as a word when they look like one, otherwise spelled; digits read one by one."""
    out = []
    for part in re.findall(r"[A-Za-z]+|\d+|.", tok):
        if part.isdigit():
            out.append(" ".join(DIGITS[int(d)] for d in part))
        elif part.isalpha():
            plain = (part.islower() or (part[0].isupper() and part[1:].islower())) and part.lower() != "www"
            out.append(part.lower() if plain and len(part) <= 14 else " ".join(part.lower()))
        else:
            out.append(URL_SYMBOLS.get(part, ""))
    return " ".join(x for x in out if x)


def _say_link(raw: str, mode: str) -> str:
    trail = ""
    while raw and raw[-1] in ".,;:!?)]}\"'":
        trail, raw = raw[-1] + trail, raw[:-1]
    if mode == "skip":
        return trail
    scheme = ""
    m = re.match(r"(?i)(https?)://", raw)
    if m:
        scheme, raw = m.group(1), raw[m.end():]
    if mode == "domain":
        raw = re.sub(r"(?i)^www\.", "", raw).split("/")[0].split("?")[0]
        return _say_token(raw) + trail
    spoken = _say_token(raw)
    if scheme:
        spoken = " ".join(scheme.lower()) + " colon slash slash " + spoken
    return spoken + trail


def speak_links(text: str, mode: str = "full") -> str:
    if "@" in text:
        text = EMAIL_RE.sub(lambda m: (_say_token(m.group(0).split("@")[0]) + " at " + _say_token(m.group(0).split("@", 1)[1]))
                            if mode != "skip" else "", text)
    return URL_RE.sub(lambda m: _say_link(m.group(0), mode), text)


def quiet_symbols(text: str) -> str:
    """Brackets, braces and markup characters are not read aloud; brackets and dashes become a short pause (comma)."""
    t = re.sub(r"[(\[{]\s*", ", ", text)
    t = re.sub(r"\s*[)\]}]", ", ", t)
    t = re.sub(r"\s*[\u2013\u2014]\s*", ", ", t)
    t = t.replace("&", " and ")
    t = re.sub(r"[\u201c\u201d\"*_~`#|\\^<>/\u2022\u00b7\u25cf\u25a0\u25aa]", " ", t)
    t = re.sub(r"\s+,", ",", t)
    t = re.sub(r",(\s*,)+", ",", t)
    t = re.sub(r",\s*([.!?\u0964])", r"\1", t)
    t = re.sub(r"^\s*,\s*", "", t)
    return re.sub(r"[ \t]{2,}", " ", t).strip()


# ---------------- Indian English (en-IN): lakh / crore, rupees, day-first dates ----------------
def int_to_words_in(n: int) -> str:
    """Indian numbering: 1,50,000 = one lakh fifty thousand; 12,00,00,000 = twelve crore."""
    if n < 0:
        return "minus " + int_to_words_in(-n)
    if n < 1000:
        return int_to_words(n)
    parts = []
    for size, name in ((10 ** 7, "crore"), (10 ** 5, "lakh"), (1000, "thousand")):
        q, n = divmod(n, size)
        if q:
            parts.append(f"{int_to_words_in(q)} {name}")
    if n:
        parts.append(int_to_words(n))
    return " ".join(parts)


IN_NUM_RE = re.compile(r"(?<![\w.,/-])(\d{1,2}(?:,\d{2})*,\d{3}|\d{1,3}(?:,\d{3})+|\d{5,9})(?![\w,/-]|\.\d)")
MAGNITUDE = r"(lakhs?|crores?|million|billion|thousand)"
MONEY_MAG_RE = re.compile(r"(?<![\w])(\$|€|£|₹|Rs\.?|INR)\s?(\d+(?:\.\d+)?)\s?" + MAGNITUDE + r"(?![\w])", re.I)


def _money_mag(m) -> str:
    one, many = CURRENCY[m.group(1).rstrip(".") if m.group(1).lower() != "inr" else "INR"][:2]
    n = m.group(2)
    spoken = int_to_words(int(n)) if n.isdigit() and int(n) < 1000 else n
    return f"{spoken} {m.group(3).lower()} {one if n == '1' else many}"


def _in_number(m) -> str:
    n = int(m.group(1).replace(",", ""))
    if n < 100000 and "," not in m.group(1):
        return m.group(0)                      # plain 4-digit things (years) stay as they are
    return int_to_words_in(n)


def _date_slash_in(m) -> str:
    """Indian dates are day first: 03/04/2026 = 3 April 2026."""
    a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if 1 <= a <= 31 and 1 <= b <= 12:
        return f"{ordinal_words(a)} of {MONTHS[b - 1]}, {y}"
    return m.group(0)


def _money_in(m) -> str:
    sym = m.group(1).rstrip(".")
    one, many, c1, cm = CURRENCY[sym if sym.lower() != "inr" else "INR"]
    num = m.group(2).replace(",", "")
    whole, _, frac = num.partition(".")
    w = int(whole or 0)
    out = f"{int_to_words_in(w)} {one if w == 1 else many}"
    if frac:
        paise = int((frac + "0")[:2])
        if paise:
            out += f" and {int_to_words(paise)} {c1 if paise == 1 else cm}"
    return out


def normalize_en(text: str, acronyms: bool = True, url_mode: str = "full", indian: bool = False) -> str:
    t = speak_links(text, url_mode)
    t = t.translate(SUPERSUB) if re.search(r"[A-Z][a-z]?[₀-₉]", t) else t
    t = MONEY_MAG_RE.sub(_money_mag, t)                        # Rs 5 lakh -> 5 lakh rupees
    t = CUR_RE.sub(_money_in if indian else _money, t)
    t = DATE_ISO.sub(_date_iso, t)
    t = DATE_SLASH.sub(_date_slash_in if indian else _date_slash, t)
    t = UNIT_RE.sub(_units, t)
    t = re.sub(r"(\d)\s?%", r"\1 percent", t)
    if indian:
        t = IN_NUM_RE.sub(_in_number, t)
    t = CHEM_TOKEN.sub(lambda m: _spell_chem(m.group(1)) if _chem_valid(m.group(1)) else m.group(0), t)
    if MATH_HINT.search(t):
        t = _math(t)
    if acronyms:
        t = ACRO_RE.sub(_acro, t)
    return t


def _numbers_outside_links(text: str, lang: str) -> str:
    """Numbers to words in the voice's language, leaving links and e-mail addresses untouched."""
    from . import numwords
    spans = sorted([m.span() for m in EMAIL_RE.finditer(text)] + [m.span() for m in URL_RE.finditer(text)])
    out, pos = [], 0
    for a, b in spans:
        if a < pos:
            continue
        out += [numwords.speak_numbers(text[pos:a], lang), text[a:b]]
        pos = b
    out.append(numwords.speak_numbers(text[pos:], lang))
    return "".join(out)


def normalize(text: str, lang: str, url_mode: str = "full") -> str:
    if lang.split("-")[0].lower() == "en":
        return normalize_en(text, url_mode=url_mode, indian=lang.lower() == "en-in")
    return _numbers_outside_links(text, lang)


# ---------------- scanner ----------------
STOP = set("The A An And Or But If Then When While Where What Why How Who Which That This These Those It He She They We You I In On At To Of For "
           "By With From As Is Are Was Were Be Been Not No Yes So Do Does Did Can Could Will Would Should May Might Must Mr Mrs Ms Dr My Our Your "
           "His Her Their Its There Here Chapter Page Section Figure Table Example Note".split())


def _script_of(ch: str) -> str:
    o = ord(ch)
    if 0x0900 <= o <= 0x0DFF or 0x0600 <= o <= 0x06FF:
        return "indic"
    return "latin" if ch.isascii() and ch.isalpha() else "other"


def scan(text: str, lang: str = "en-US", limit: int = 200) -> list[dict]:
    """Terms worth checking. suggestion = our spoken form ('' = please type how it should sound)."""
    out: dict[tuple, dict] = {}

    def add(term, kind, suggestion=""):
        k = (term, kind)
        if k in out:
            out[k]["count"] += 1
        else:
            out[k] = {"term": term, "kind": kind, "count": 1, "suggestion": suggestion}

    en = lang.split("-")[0].lower() == "en"
    chem_tokens = [m.group(1) for m in CHEM_TOKEN.finditer(text) if _chem_valid(m.group(1))]
    for m in EMAIL_RE.finditer(text):
        add(m.group(0), "e-mail", speak_links(m.group(0)))
    for m in URL_RE.finditer(text):
        add(m.group(0), "link", speak_links(m.group(0)))
    for m in CUR_RE.finditer(text):
        add(m.group(0), "currency", _money(m))
    for m in DATE_ISO.finditer(text):
        add(m.group(0), "date", _date_iso(m))
    for m in DATE_SLASH.finditer(text):
        s = _date_slash(m)
        add(m.group(0), "date", s if s != m.group(0) else "")           # ambiguous dates: user decides
    for m in UNIT_RE.finditer(text):
        add(m.group(0), "unit", _units(m))
    for m in CHEM_TOKEN.finditer(text):
        if _chem_valid(m.group(1)):
            add(m.group(1), "chemical formula", _spell_chem(m.group(1)))
    for line in re.split(r"(?<=[.!?\n])\s+", text):
        if MATH_HINT.search(line) and len(line) < 160 and re.search(r"[=^√≤≥≠±×÷]|\d\s[+\-*]\s\d", line):
            add(line.strip(), "maths", _math(line.strip()))
    if en:
        for m in ACRO_RE.finditer(text):
            w = m.group(1)
            if w not in KEEP_WORDS and not ROMAN.match(w) and not _chem_valid(w) and not any(w in tok for tok in chem_tokens):
                add(w, "acronym", " ".join(w))
    names = Counter()
    for m in re.finditer(r"(?:(?<=[a-z,;] )|(?<=Dr\. )|(?<=Mr\. )|(?<=Mrs\. )|(?<=Ms\. )|(?<=Prof\. ))([A-Z][a-z]{2,}(?: [A-Z][a-z]{2,})?)\b", text):
        w = m.group(1)
        if w.split()[0] not in STOP:
            names[w] += 1
    for w, c in names.most_common(60):
        out[(w, "possible name")] = {"term": w, "kind": "possible name", "count": c, "suggestion": ""}
    latin = sum(1 for ch in text[:5000] if _script_of(ch) == "latin")
    indic = sum(1 for ch in text[:5000] if _script_of(ch) == "indic")
    if latin and indic:                                                # mixed-script text
        minority = "latin" if indic > latin else "indic"
        for w in re.findall(r"\w{3,}", text):
            if _script_of(w[0]) == minority:
                add(w, "other-language word")
    res = sorted(out.values(), key=lambda d: (-bool(d["suggestion"]), -d["count"]))
    return res[:limit]
