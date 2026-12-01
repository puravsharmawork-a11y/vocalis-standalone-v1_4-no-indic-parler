"""Language registry: for each language, which voice engine to prefer, which translator to prefer, and a plain-language note.

PROVISIONAL: the order below is a best guess from model cards and the model research in FEATURES_AND_MODELS.md, not from listening
tests. Run  python -m vocalis bakeoff --lang hi-IN  and let native speakers score the samples, then edit ORDER here."""
from .translate import INDIC_T2

INDIAN = ["bn-IN", "mr-IN", "te-IN", "ta-IN", "kn-IN", "ml-IN", "gu-IN", "pa-IN", "as-IN", "ne-NP", "sa-IN", "mai-IN", "doi-IN",
          "brx-IN", "bh-IN", "mag-IN", "hne-IN"]
# language -> engines in order of preference (first installed engine that has a voice wins)
ORDER: dict[str, list[str]] = {
    "en-US": ["kokoro", "chatterbox", "azure", "espeak"],
    "en-GB": ["kokoro", "chatterbox", "azure", "espeak"],
    "en-IN": ["svara", "azure", "espeak"],
    "hi-IN": ["svara", "azure", "kokoro", "espeak"],
    "or-IN": ["azure", "espeak"],
    "ur-IN": ["azure", "espeak"],
    "es-ES": ["kokoro", "chatterbox", "azure", "espeak"], "fr-FR": ["kokoro", "chatterbox", "azure", "espeak"],
    "it-IT": ["kokoro", "chatterbox", "azure", "espeak"], "pt-BR": ["kokoro", "chatterbox", "azure", "espeak"],
    "de-DE": ["chatterbox", "azure", "espeak"],
}
for _c in INDIAN:
    ORDER[_c] = ["svara", "azure", "espeak"]
DEFAULT_ORDER = ["chatterbox", "azure", "espeak"]       # every other language
NOTES = {"en-IN": "Indian English accent: svara-TTS (free, runs on this computer, GPU recommended) or Azure Neerja / Prabhat (cloud). "
                  "Numbers are read the Indian way (lakh, crore), dates day-first, Rs / rupees.",
         "hi-IN": "Kokoro's own author grades its Hindi C; svara / Azure should be compared by ear.",
         "de-DE": "No natural open German voice in Kokoro; Chatterbox or Azure.",
         "ur-IN": "No open natural Urdu voice built in; Azure or the robotic eSpeak voice."}


def translator_for(lang: str) -> str:
    code = lang.split("-")[0].lower()
    return "IndicTrans2 (then Argos)" if code in INDIC_T2 and code != "en" else "Argos Translate"


def best_voice(reg, language: str, gender: str = "female") -> str | None:
    """Voice key of the preferred installed engine for this language, or None if no voice speaks it."""
    pool = [v for v in reg.voices.values() if v.language == language] or \
           [v for v in reg.voices.values() if v.language.split("-")[0] == language.split("-")[0]]
    if not pool:
        return None
    order = ORDER.get(language, DEFAULT_ORDER)
    for eng in order + [v.engine for v in pool]:
        mine = [v for v in pool if v.engine == eng]
        if mine:
            pick = next((v for v in mine if v.gender == gender), mine[0])
            return pick.key
    return None


def table(reg) -> list[dict]:
    """One row per language that has at least one voice: chosen voice, engine order, translator, note."""
    from .engines.registry import LANGUAGE_NAMES
    rows = []
    for lang in sorted({v.language for v in reg.voices.values()}, key=lambda c: LANGUAGE_NAMES.get(c, c)):
        key = best_voice(reg, lang)
        rows.append({"code": lang, "name": LANGUAGE_NAMES.get(lang, lang), "best_voice": key,
                     "engine": reg.voice(key).engine if key else None, "preferred_order": ORDER.get(lang, DEFAULT_ORDER),
                     "translator": translator_for(lang), "note": NOTES.get(lang, "")})
    return rows
