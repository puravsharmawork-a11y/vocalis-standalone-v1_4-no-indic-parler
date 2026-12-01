"""Kokoro-82M (Apache-2.0): small, good on a normal CPU. Best English; Hindi voices are graded 'C'
by the model author, so judge them by listening before promising anything."""
import importlib.util

import numpy as np

from .base import Engine, Voice

LANG_CODES = {"en-US": "a", "en-GB": "b", "hi-IN": "h", "es-ES": "e", "fr-FR": "f", "it-IT": "i", "pt-BR": "p"}
_C = "Hindi quality is average (author grade C) - test it"
VOICES = [
    ("af_heart", "Heart", "en-US", "female", "Best English voice"), ("af_nicole", "Nicole", "en-US", "female", ""),
    ("af_bella", "Bella", "en-US", "female", ""), ("af_sarah", "Sarah", "en-US", "female", ""), ("af_sky", "Sky", "en-US", "female", ""),
    ("af_nova", "Nova", "en-US", "female", ""), ("af_jessica", "Jessica", "en-US", "female", ""),
    ("am_adam", "Adam", "en-US", "male", ""), ("am_michael", "Michael", "en-US", "male", ""), ("am_echo", "Echo", "en-US", "male", ""),
    ("am_eric", "Eric", "en-US", "male", ""), ("am_liam", "Liam", "en-US", "male", ""), ("am_onyx", "Onyx", "en-US", "male", ""),
    ("bf_emma", "Emma", "en-GB", "female", ""), ("bf_alice", "Alice", "en-GB", "female", ""), ("bf_isabella", "Isabella", "en-GB", "female", ""),
    ("bf_lily", "Lily", "en-GB", "female", ""), ("bm_george", "George", "en-GB", "male", ""), ("bm_daniel", "Daniel", "en-GB", "male", ""),
    ("bm_fable", "Fable", "en-GB", "male", ""), ("bm_lewis", "Lewis", "en-GB", "male", ""),
    ("hf_alpha", "Alpha", "hi-IN", "female", _C), ("hf_beta", "Beta", "hi-IN", "female", _C),
    ("hm_omega", "Omega", "hi-IN", "male", _C), ("hm_psi", "Psi", "hi-IN", "male", _C),
    ("ef_dora", "Dora", "es-ES", "female", ""), ("em_alex", "Alex", "es-ES", "male", ""),
    ("ff_siwis", "Siwis", "fr-FR", "female", ""),
    ("if_sara", "Sara", "it-IT", "female", ""), ("im_nicola", "Nicola", "it-IT", "male", ""),
    ("pf_dora", "Dora", "pt-BR", "female", ""), ("pm_alex", "Alex", "pt-BR", "male", ""),
]


class KokoroEngine(Engine):
    name, label = "kokoro", "Kokoro (natural English, Hindi, 5 more)"
    max_chars = 450

    def __init__(self):
        self._pipes: dict[str, object] = {}

    @classmethod
    def available(cls):
        return importlib.util.find_spec("kokoro") is not None

    def voices(self):
        acc = {"en-US": "American", "en-GB": "British"}
        return [Voice("kokoro", i, l, lang, g, n, accent=acc.get(lang, "")) for i, l, lang, g, n in VOICES]

    def _pipeline(self, language: str):
        code = LANG_CODES[language]
        if code not in self._pipes:
            from kokoro import KPipeline   # heavy import: only when first used

            self._pipes[code] = KPipeline(lang_code=code, repo_id="hexgrad/Kokoro-82M")
        return self._pipes[code]

    def synthesize(self, text, voice, speed, hint="", emotion="neutral"):
        parts = []
        for result in self._pipeline(voice.language)(text, voice=voice.id, speed=speed):
            audio = result.audio if hasattr(result, "audio") else result[2]
            if audio is None:
                continue
            parts.append(audio.detach().cpu().numpy() if hasattr(audio, "detach") else np.asarray(audio))
        return (np.concatenate(parts).astype("float32") if parts else np.zeros(0, "float32")), 24000
