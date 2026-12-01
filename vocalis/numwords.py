"""Numbers as words in many languages, so a Hindi (or French, Spanish...) voice does not just say digits.

Hindi has its own table here because the num2words package does not include it. The Hindi words were written from
knowledge of the language and have NOT been checked by a native speaker: please have one listen and correct hi_words below.
Other languages use the num2words package when it is installed (es, fr, it, pt, de, bn, te, kn, nl, pl, tr, sv, ru, ja, ko, ar)."""
import re

HI_0_99 = ("शून्य एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस बीस "
           "इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस "
           "चालीस इकतालीस बयालीस तैंतालीस चवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास पचास "
           "इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ साठ इकसठ बासठ तिरसठ चौंसठ पैंसठ छियासठ सड़सठ अड़सठ उनहत्तर सत्तर "
           "इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उनासी अस्सी "
           "इक्यासी बयासी तिरासी चौरासी पचासी छियासी सत्तासी अट्ठासी नवासी नब्बे इक्यानवे बानवे तिरानवे चौरानवे पचानवे छियानवे सत्तानवे अट्ठानवे निन्यानवे").split()
assert len(HI_0_99) == 100

NUM2WORDS = {"es": "es", "fr": "fr", "it": "it", "pt": "pt_BR", "de": "de", "bn": "bn", "te": "te", "kn": "kn",
             "nl": "nl", "pl": "pl", "tr": "tr", "sv": "sv", "ru": "ru", "ja": "ja", "ko": "ko", "ar": "ar"}
POINT = {"hi": "दशमलव", "es": "coma", "fr": "virgule", "it": "virgola", "pt": "vírgula", "de": "Komma", "bn": "দশমিক",
         "nl": "komma", "pl": "przecinek", "tr": "virgül", "sv": "komma", "ru": "запятая", "ja": "点", "ko": "점"}
PERCENT = {"hi": "प्रतिशत", "es": "por ciento", "fr": "pour cent", "it": "per cento", "pt": "por cento", "de": "Prozent",
           "bn": "শতাংশ", "nl": "procent", "pl": "procent", "tr": "yüzde", "sv": "procent", "ru": "процентов", "ko": "퍼센트"}


def hi_words(n: int) -> str:
    if n < 0:
        return "ऋण " + hi_words(-n)
    if n < 100:
        return HI_0_99[n]
    parts = []
    for size, word in ((10**7, "करोड़"), (10**5, "लाख"), (1000, "हज़ार"), (100, "सौ")):
        q, n = divmod(n, size)
        if q:
            parts.append(f"{hi_words(q)} {word}")
    if n:
        parts.append(HI_0_99[n])
    return " ".join(parts)


def supported(lang: str) -> bool:
    lang = lang.split("-")[0].lower()
    if lang == "hi":
        return True
    if lang not in NUM2WORDS:
        return False
    try:
        import num2words  # noqa: F401
        return True
    except ImportError:
        return False


def int_words(n: int, lang: str) -> str:
    lang = lang.split("-")[0].lower()
    if lang == "hi":
        return hi_words(n)
    from num2words import num2words
    return num2words(n, lang=NUM2WORDS[lang])


COMMA_DECIMAL = {"es", "fr", "it", "pt", "de", "nl", "pl", "tr", "sv", "ru"}
NUM_RE = re.compile(r"(?<![\w.])(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?\s?(%)?(?![\w])")


def speak_numbers(text: str, lang: str) -> str:
    """Digits to words in the voice's language. Very long digit strings (phone numbers, ids) are read digit by digit."""
    if not supported(lang):
        return text
    base = lang.split("-")[0].lower()
    if base in COMMA_DECIMAL:                       # 1.250,5 means 1250.5 in these languages
        text = re.sub(r"(?<![\w.,])(\d{1,3}(?:\.\d{3})+)(?!\d)", lambda m: m.group(1).replace(".", ""), text)
        text = re.sub(r"(\d),(\d{1,2})(?!\d)", r"\1.\2", text)

    def sub(m: re.Match) -> str:
        whole, frac, pct = m.group(1).replace(",", ""), m.group(2), m.group(3)
        try:
            if len(whole) > 12 or (len(whole) > 1 and whole.startswith("0")):
                out = " ".join(int_words(int(d), base) for d in whole)
            else:
                out = int_words(int(whole), base)
            if frac:
                out += f" {POINT.get(base, '')} " + " ".join(int_words(int(d), base) for d in frac)
        except Exception:
            return m.group(0)
        if pct:
            out += f" {PERCENT.get(base, '%')}"
        return " ".join(out.split()) + (" " if m.group(0).endswith(" ") else "")

    return NUM_RE.sub(sub, text)
