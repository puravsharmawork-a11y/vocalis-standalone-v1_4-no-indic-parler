"""Chatterbox (Resemble AI, MIT licence): local voice cloning from a short clip, an 'exaggeration' (emotion intensity) control and
23 languages incl. Hindi. EXPERIMENTAL here: written from the model card, not run against the real weights. GPU strongly recommended.
Outputs carry Resemble's inaudible watermark. Cloning is only allowed with the speaker's consent (the app asks for it)."""
import importlib.util
import json
import os

import numpy as np

from ..config import get_settings
from ..options import EMOTIONS
from .base import Engine, Voice

LANGS = {"ar": "ar-SA", "da": "da-DK", "de": "de-DE", "el": "el-GR", "en": "en-US", "es": "es-ES", "fi": "fi-FI", "fr": "fr-FR", "he": "he-IL",
         "hi": "hi-IN", "it": "it-IT", "ja": "ja-JP", "ko": "ko-KR", "ms": "ms-MY", "nl": "nl-NL", "no": "no-NO", "pl": "pl-PL",
         "pt": "pt-BR", "ru": "ru-RU", "sv": "sv-SE", "sw": "sw-KE", "tr": "tr-TR", "zh": "zh-CN"}


def voices_dir():
    return get_settings().home / "voices"


def list_profiles() -> list[dict]:
    out = []
    d = voices_dir()
    if d.exists():
        for p in sorted(d.glob("*.json")):
            try:
                out.append(json.loads(p.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                continue
    return out


class ChatterboxEngine(Engine):
    name, label = "chatterbox", "Chatterbox (voice cloning + emotion intensity, experimental, GPU advised)"
    max_chars = 300

    def __init__(self):
        self._models: dict[str, object] = {}
        self._device = "cpu"

    @classmethod
    def available(cls):
        return importlib.util.find_spec("chatterbox") is not None

    def voices(self):
        out = [Voice("chatterbox", f"default_{b}", f"Built-in voice ({l.split('-')[0]})", l, "female", "Experimental, GPU advised")
               for b, l in LANGS.items()]
        for p in list_profiles():
            out.append(Voice("chatterbox", f"clone_{p['id']}", f"{p['name']} (cloned)", p.get("language", "en-US"), p.get("gender", "female"),
                             "Your cloned voice", cloud=False, meta={"brand": p.get("brand", {}), "clone": True}))
        return out

    def _model(self, base: str):
        key = "en" if base == "en" else "mtl"
        if key not in self._models:
            import torch
            self._device = "cuda" if torch.cuda.is_available() else "cpu"
            if key == "en":
                from chatterbox.tts import ChatterboxTTS
                self._models[key] = ChatterboxTTS.from_pretrained(device=self._device)
            else:
                from chatterbox.mtl_tts import ChatterboxMultilingualTTS
                self._models[key] = ChatterboxMultilingualTTS.from_pretrained(device=self._device)
        return self._models[key]

    def synthesize(self, text, voice, speed, hint="", emotion="neutral"):
        import torch
        from .. import dsp
        base = voice.language.split("-")[0]
        model = self._model(base)
        ref = None
        if voice.id.startswith("clone_"):
            ref = str(voices_dir() / f"{voice.id[6:]}.wav")
            if not os.path.exists(ref):
                raise ValueError("The reference recording for this cloned voice was deleted.")
        torch.manual_seed(1234)                                   # same seed every call = a consistent voice across chapters
        kw = dict(audio_prompt_path=ref, exaggeration=EMOTIONS.get(emotion, EMOTIONS["neutral"])[7], cfg_weight=0.5)
        wav = model.generate(text, language_id=base, **kw) if base != "en" else model.generate(text, **kw)
        audio = wav.squeeze().detach().cpu().numpy().astype(np.float32)
        if abs(speed - 1.0) > 0.02:                               # the model has no speed knob: stretch without changing pitch
            audio = dsp.time_stretch(audio, speed)
        return audio, int(model.sr)
