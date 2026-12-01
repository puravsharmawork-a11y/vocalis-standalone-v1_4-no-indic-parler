"""Optional offline translation, so English text can be SPOKEN in Hindi, Bengali, etc.

Why this exists: a speech voice only knows how to pronounce ITS OWN language. Give a Hindi voice English
words and it cannot read them (it just says the numbers). To hear English text in Hindi, the text must first
be translated. This uses Argos Translate, which runs fully on this computer (no text leaves it).
Models are downloaded once with:  python -m vocalis download-translation
"""
import importlib.util
import threading

from .textproc import detect_language

SUPPORTED = {"en", "hi", "bn", "ur", "es", "fr", "de", "it", "pt"}   # what Argos Translate can do
NON_LATIN = {"hi", "bn", "ta", "te", "mr", "gu", "kn", "ml", "pa", "or", "as", "ne", "ur", "sa", "mai", "doi", "brx", "bh", "mag", "hne"}
DEVANAGARI = {"hi", "mr", "ne", "sa", "mai", "doi", "brx", "bh", "mag", "hne"}   # voices that share the Devanagari script
# IndicTrans2 (AI4Bharat, MIT licence): much better English <-> Indian-language translation than Argos. Optional.
INDIC_T2 = {"en": "eng_Latn", "hi": "hin_Deva", "bn": "ben_Beng", "ta": "tam_Taml", "te": "tel_Telu", "mr": "mar_Deva",
            "gu": "guj_Gujr", "kn": "kan_Knda", "ml": "mal_Mlym", "pa": "pan_Guru", "or": "ory_Orya", "as": "asm_Beng",
            "ne": "npi_Deva", "ur": "urd_Arab", "sa": "san_Deva", "mai": "mai_Deva", "doi": "doi_Deva", "brx": "brx_Deva"}
IT2_MODELS = {"en-indic": "ai4bharat/indictrans2-en-indic-dist-200M", "indic-en": "ai4bharat/indictrans2-indic-en-dist-200M"}
NAMES = {"en": "English", "hi": "Hindi", "bn": "Bengali", "ur": "Urdu", "es": "Spanish", "fr": "French",
         "de": "German", "it": "Italian", "pt": "Portuguese", "ta": "Tamil", "te": "Telugu", "mr": "Marathi",
         "gu": "Gujarati", "kn": "Kannada", "ml": "Malayalam", "pa": "Punjabi", "or": "Odia", "as": "Assamese",
         "ne": "Nepali", "sa": "Sanskrit", "mai": "Maithili", "doi": "Dogri", "brx": "Bodo", "bh": "Bhojpuri",
         "mag": "Magahi", "hne": "Chhattisgarhi"}
_lock = threading.Lock()


class TranslateError(ValueError):
    """Message is safe to show to the user."""


def base(code: str) -> str:
    return code.split("-")[0].lower()


def it2_available() -> bool:
    has = importlib.util.find_spec
    return bool(has("transformers") and has("torch") and (has("IndicTransToolkit") or has("IndicTransTokenizer")))


def available() -> bool:
    return importlib.util.find_spec("argostranslate") is not None or it2_available()


def _covered(code: str) -> bool:
    return code in SUPPORTED or (code in INDIC_T2 and it2_available())


def plan(text: str, voice_language: str, mode: str = "auto") -> str | None:
    """Decide if translation is needed. Returns the source language code, or None for 'read as typed'.
    Raises TranslateError with a friendly message if it is needed but cannot be done."""
    tgt = base(voice_language)
    mode = (mode or "auto").lower()
    if mode == "off":
        return None
    detected = detect_language(text)                     # script-based; None = Latin letters
    if mode == "auto":
        if detected is None and tgt in NON_LATIN:
            src = "en"                                   # Latin text + Indian-script voice
        elif detected and base(detected) != tgt:
            if base(detected) == "hi" and tgt in DEVANAGARI:
                return None                              # same script (Marathi, Nepali, Bhojpuri...): read as typed
            src = base(detected)                         # e.g. Hindi text + Tamil voice
        else:
            return None
    else:
        src = mode                                       # user said "translate from <code>"
    if src == tgt:
        return None
    s, t = NAMES.get(src, src), NAMES.get(tgt, tgt)
    if not _covered(src) or not _covered(tgt):
        raise TranslateError(
            f"This text is in {s} but the voice speaks {t}, and offline translation does not cover {t if not _covered(tgt) else s}. "
            f"Choose a voice that matches the text's language, or paste the text already written in {t}.")
    if not available():
        raise TranslateError(
            f"This text is in {s} but the voice speaks {t}. A voice can only read its own language, so the text must be "
            f"translated first. Translation is not installed: run setup again and say Y to translation (see README), "
            f"or choose a {s} voice, or turn translation Off to read the text as typed.")
    return src


def _backend(text: str, src: str, tgt: str) -> str:                 # replaced in tests
    import argostranslate.translate as at

    return at.translate(text, src, tgt)


def _ensure_pair(src: str, tgt: str) -> None:
    import argostranslate.package as ap
    import argostranslate.translate as at

    langs = {l.code: l for l in at.get_installed_languages()}
    if src in langs and any(t.to_lang.code == tgt for t in langs[src].translations_from):
        return
    if src != "en" and tgt != "en":                                 # go through English
        _ensure_pair(src, "en")
        _ensure_pair("en", tgt)
        return
    try:
        ap.update_package_index()
        pkgs = ap.get_available_packages()
    except Exception as e:
        raise TranslateError("The translation model for this language pair is not installed and could not be "
                             "downloaded (no internet). Run  python -m vocalis download-translation  once while online.") from e
    pkg = next((p for p in pkgs if p.from_code == src and p.to_code == tgt), None)
    if pkg is None:
        raise TranslateError(f"No offline translation model exists for {NAMES.get(src, src)} to {NAMES.get(tgt, tgt)}.")
    ap.install_from_path(pkg.download())


def translate_text(text: str, src: str, tgt: str) -> str:
    if not text.strip() or src == tgt:
        return text
    with _lock:
        if _backend is _real_backend and _use_it2(src, tgt):
            out = _it2_translate(text, src, tgt)
        else:
            if _backend is _real_backend:
                _ensure_pair(src, tgt)
            out = _backend(text, src, tgt)
    if not out or not out.strip():
        raise TranslateError("Translation returned nothing for part of the text.")
    return out


_real_backend = _backend

_it2_cache: dict = {}


def _use_it2(src: str, tgt: str) -> bool:
    """IndicTrans2 is preferred whenever it is installed and covers both languages."""
    return it2_available() and src in INDIC_T2 and tgt in INDIC_T2


def _it2_load(direction: str):
    if direction not in _it2_cache:
        import torch
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
        try:
            from IndicTransToolkit.processor import IndicProcessor
        except ImportError:
            from IndicTransTokenizer import IndicProcessor
        name = IT2_MODELS[direction]
        device = "cuda" if torch.cuda.is_available() else "cpu"
        try:
            tok = AutoTokenizer.from_pretrained(name, trust_remote_code=True)
            model = AutoModelForSeq2SeqLM.from_pretrained(name, trust_remote_code=True).to(device).eval()
        except Exception as e:
            raise TranslateError("The IndicTrans2 model could not be loaded (not downloaded yet, no internet, or its terms were not "
                                 "accepted on huggingface.co). Run  python -m vocalis download-translation --indictrans  while online.") from e
        _it2_cache[direction] = (tok, model, IndicProcessor(inference=True), device)
    return _it2_cache[direction]


def _it2_step(text: str, src: str, tgt: str) -> str:
    import torch
    direction = "en-indic" if src == "en" else "indic-en"
    tok, model, ip, device = _it2_load(direction)
    batch = ip.preprocess_batch([text], src_lang=INDIC_T2[src], tgt_lang=INDIC_T2[tgt])
    inputs = tok(batch, truncation=True, padding="longest", return_tensors="pt", return_attention_mask=True).to(device)
    with torch.no_grad():
        out = model.generate(**inputs, use_cache=True, min_length=0, max_length=256, num_beams=5, num_return_sequences=1)
    with tok.as_target_tokenizer():
        decoded = tok.batch_decode(out.detach().cpu().tolist(), skip_special_tokens=True, clean_up_tokenization_spaces=True)
    return ip.postprocess_batch(decoded, lang=INDIC_T2[tgt])[0]


def _it2_translate(text: str, src: str, tgt: str) -> str:
    if src != "en" and tgt != "en":                                  # Indian language to Indian language: go through English
        return _it2_step(_it2_step(text, src, "en"), "en", tgt)
    return _it2_step(text, src, tgt)


def download_indictrans() -> None:
    for d in IT2_MODELS:
        print(f"Downloading IndicTrans2 ({d}) ...")
        _it2_load(d)


def download_pairs(codes: list[str]) -> None:
    for c in codes:
        for a, b in (("en", c), (c, "en")):
            print(f"Installing translation {a} -> {b} ...")
            _ensure_pair(a, b)
