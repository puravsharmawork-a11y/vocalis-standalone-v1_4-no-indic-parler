"""Finds the installed engines and exposes one merged voice list."""
from functools import lru_cache

from .. import packs
from ..config import get_settings
from .base import Engine, Voice
from .azure import AzureEngine
from .chatterbox import ChatterboxEngine
from .espeak import EspeakEngine
from .kokoro import KokoroEngine
from .mock import MockEngine
from .svara import SvaraEngine

ALL = {"kokoro": KokoroEngine, "chatterbox": ChatterboxEngine, "svara": SvaraEngine, "azure": AzureEngine,
       "espeak": EspeakEngine, "mock": MockEngine}
LANGUAGE_NAMES = {
    "en-US": "English (US)", "en-GB": "English (UK)", "en-IN": "English (India)", "hi-IN": "Hindi",
    "bn-IN": "Bengali", "ta-IN": "Tamil", "te-IN": "Telugu", "mr-IN": "Marathi", "gu-IN": "Gujarati",
    "kn-IN": "Kannada", "ml-IN": "Malayalam", "pa-IN": "Punjabi", "or-IN": "Odia", "as-IN": "Assamese",
    "ne-NP": "Nepali", "bh-IN": "Bhojpuri", "mag-IN": "Magahi", "hne-IN": "Chhattisgarhi", "mai-IN": "Maithili",
    "brx-IN": "Bodo", "doi-IN": "Dogri", "sa-IN": "Sanskrit", "ur-IN": "Urdu", "es-ES": "Spanish", "fr-FR": "French", "de-DE": "German",
    "it-IT": "Italian", "pt-BR": "Portuguese (Brazil)",
    "en-AU": "English (Australia)", "en-CA": "English (Canada)", "en-IE": "English (Ireland)", "en-NZ": "English (New Zealand)",
    "en-ZA": "English (South Africa)", "en-SG": "English (Singapore)", "en-PH": "English (Philippines)", "en-KE": "English (Kenya)",
    "en-NG": "English (Nigeria)", "de-AT": "German (Austria)", "de-CH": "German (Switzerland)", "fr-CA": "French (Canada)",
    "fr-BE": "French (Belgium)", "es-MX": "Spanish (Mexico)", "es-US": "Spanish (US)", "es-AR": "Spanish (Argentina)",
    "pt-PT": "Portuguese (Portugal)", "da-DK": "Danish", "el-GR": "Greek", "fi-FI": "Finnish", "he-IL": "Hebrew", "ms-MY": "Malay",
    "no-NO": "Norwegian", "sw-KE": "Swahili",
    "ar-SA": "Arabic", "zh-CN": "Chinese (Mandarin)", "ja-JP": "Japanese", "ko-KR": "Korean", "ru-RU": "Russian",
    "nl-NL": "Dutch", "pl-PL": "Polish", "tr-TR": "Turkish", "sv-SE": "Swedish",
}
SAMPLES = {   # one short sentence per language for the Preview button (written in that language)
    "en": "Hello, this is a short preview of this voice.", "hi": "नमस्ते, यह इस आवाज़ का एक छोटा सा नमूना है।",
    "fr": "Bonjour, ceci est un court aperçu de cette voix.", "de": "Hallo, dies ist eine kurze Vorschau dieser Stimme.",
    "es": "Hola, esta es una breve muestra de esta voz.", "it": "Ciao, questa è una breve anteprima di questa voce.",
    "pt": "Olá, esta é uma breve amostra desta voz.", "pa": "ਸਤ ਸ੍ਰੀ ਅਕਾਲ, ਇਹ ਇਸ ਆਵਾਜ਼ ਦੀ ਇੱਕ ਛੋਟੀ ਜਿਹੀ ਝਲਕ ਹੈ।",
    "bn": "নমস্কার, এটি এই কণ্ঠস্বরের একটি ছোট নমুনা।", "ta": "வணக்கம், இது இந்தக் குரலின் ஒரு சிறிய மாதிரி.",
    "gu": "નમસ્તે, આ આ અવાજનો એક નાનો નમૂનો છે.", "te": "నమస్కారం, ఇది ఈ స్వరం యొక్క చిన్న నమూనా.",
    "mr": "नमस्कार, हा या आवाजाचा एक छोटा नमुना आहे.", "kn": "ನಮಸ್ಕಾರ, ಇದು ಈ ಧ್ವನಿಯ ಒಂದು ಸಣ್ಣ ಮಾದರಿ.",
    "ml": "നമസ്കാരം, ഇത് ഈ ശബ്ദത്തിന്റെ ഒരു ചെറിയ സാമ്പിൾ ആണ്.", "or": "ନମସ୍କାର, ଏହା ଏହି ସ୍ୱରର ଏକ ଛୋଟ ନମୁନା।",
    "ur": "السلام علیکم، یہ اس آواز کا ایک مختصر نمونہ ہے۔", "ar": "مرحبا، هذه معاينة قصيرة لهذا الصوت.",
    "zh": "你好，这是这个声音的简短试听。", "ja": "こんにちは、これはこの音声の短いプレビューです。",
    "ko": "안녕하세요, 이것은 이 음성의 짧은 미리듣기입니다.", "ru": "Здравствуйте, это короткий образец этого голоса.",
    "nl": "Hallo, dit is een korte voorbeeldweergave van deze stem.", "pl": "Cześć, to jest krótka próbka tego głosu.",
    "tr": "Merhaba, bu sesin kısa bir önizlemesidir.", "sv": "Hej, det här är en kort förhandsvisning av rösten.",
}


PRIORITY_MISSING = ("en-IN", "hi-IN")
INDIAN_HOWTO = ("No voice for this is installed yet. Run setup again and answer Y to 'Indian voices' "
                "(or set VOCALIS_AZURE_KEY for the cloud Indian voices).")


def indian_rank(code: str) -> int:
    if code == "en-IN":
        return 0
    if code.endswith("-IN") or code == "ne-NP":
        return 1
    return 2


class Registry:
    def __init__(self, names: list[str]):
        self.engines: dict[str, Engine] = {}
        self.skipped: dict[str, str] = {}
        self.lock = __import__("threading").Lock()          # one speech call at a time (models are not thread-safe)
        for n in names:
            cls = ALL.get(n)
            if cls is None:
                self.skipped[n] = "unknown engine"
            elif not cls.available():
                self.skipped[n] = "not installed"
            else:
                self.engines[n] = cls()
        self.refresh()

    def refresh(self) -> None:
        """Rebuild the voice list (also picks up newly cloned voices)."""
        self.voices: dict[str, Voice] = {v.key: v for e in self.engines.values() for v in e.voices()}

    def voice(self, key: str) -> Voice:
        if key not in self.voices:
            raise KeyError(key)
        return self.voices[key]

    def engine_for(self, voice: Voice) -> Engine:
        return self.engines[voice.engine]

    def languages(self) -> list[dict]:
        """Indian English first, then the Indian languages, then everything else (A to Z)."""
        codes = sorted({v.language for v in self.voices.values()},
                       key=lambda c: (indian_rank(c), LANGUAGE_NAMES.get(c, c)))
        return [{"code": c, "name": LANGUAGE_NAMES.get(c, c)} for c in codes]

    def missing_indian(self) -> list[dict]:
        """Indian English / Hindi entries with no installed voice, so the app can show them with a how-to instead of hiding them."""
        have = {v.language for v in self.voices.values()}
        return [{"code": c, "name": LANGUAGE_NAMES[c], "how": INDIAN_HOWTO} for c in PRIORITY_MISSING if c not in have]

    def info(self) -> dict:
        need = {n: packs.engine_pack_missing(n) for n in self.engines}      # engine -> pack id still to download, or None
        return {"engines": [{"name": n, "label": e.label} for n, e in self.engines.items()],
                "not_available": self.skipped, "languages": self.languages(), "missing_indian": self.missing_indian(),
                "voices": [dict(v.public(), sample=SAMPLES.get(v.language.split("-")[0], ""), needs_pack=need.get(v.engine))
                           for v in self.voices.values()]}


def resolve_names(setting: str) -> list[str]:
    if setting.strip().lower() == "auto":
        names = [n for n in ("kokoro", "chatterbox", "svara", "azure", "espeak") if ALL[n].available()]
        return names or ["mock"]
    return [n.strip() for n in setting.split(",") if n.strip()]


@lru_cache(maxsize=4)
def _cached(setting: str) -> Registry:
    return Registry(resolve_names(setting))


def get_registry() -> Registry:
    return _cached(get_settings().engines)
