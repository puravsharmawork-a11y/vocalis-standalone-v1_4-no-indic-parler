"""eSpeak-NG: robotic, but tiny, offline and covers dozens of languages incl. most Indian ones.
Used as a broad-coverage fallback; Kokoro sounds far better where they exist."""
import io
import shutil
import subprocess

import numpy as np
import soundfile as sf

from .base import Engine, Voice

# (voice code, label, BCP-47)
LANGS = [
    ("en-us", "English (US)", "en-US"), ("en-gb", "English (UK)", "en-GB"), ("hi", "Hindi", "hi-IN"),
    ("bn", "Bengali", "bn-IN"), ("ta", "Tamil", "ta-IN"), ("te", "Telugu", "te-IN"), ("mr", "Marathi", "mr-IN"),
    ("gu", "Gujarati", "gu-IN"), ("kn", "Kannada", "kn-IN"), ("ml", "Malayalam", "ml-IN"),
    ("pa", "Punjabi", "pa-IN"), ("or", "Odia", "or-IN"), ("as", "Assamese", "as-IN"), ("ne", "Nepali", "ne-NP"),
    ("ur", "Urdu", "ur-IN"), ("es", "Spanish", "es-ES"), ("fr", "French", "fr-FR"), ("de", "German", "de-DE"),
    ("it", "Italian", "it-IT"), ("pt-br", "Portuguese (Brazil)", "pt-BR"),
    ("ar", "Arabic", "ar-SA"), ("cmn", "Chinese (Mandarin)", "zh-CN"), ("ja", "Japanese", "ja-JP"), ("ko", "Korean", "ko-KR"),
    ("ru", "Russian", "ru-RU"), ("nl", "Dutch", "nl-NL"), ("pl", "Polish", "pl-PL"), ("tr", "Turkish", "tr-TR"),
    ("sv", "Swedish", "sv-SE"),
]


def _binary() -> str | None:
    return shutil.which("espeak-ng") or shutil.which("espeak")


class EspeakEngine(Engine):
    name, label = "espeak", "eSpeak NG (basic, many languages)"
    max_chars = 600

    @classmethod
    def available(cls):
        return _binary() is not None

    def voices(self):
        out = []
        for code, label, bcp in LANGS:
            out.append(Voice("espeak", code, f"{label} - basic male", bcp, "male", "Robotic fallback voice"))
            out.append(Voice("espeak", f"{code}+f3", f"{label} - basic female", bcp, "female", "Robotic fallback voice"))
        return out

    def synthesize(self, text, voice, speed, hint="", emotion="neutral"):
        wpm = int(max(80, min(450, 165 * speed)))
        proc = subprocess.run([_binary(), "-v", voice.id, "-s", str(wpm), "--stdout"],
                              input=text.encode("utf-8"), capture_output=True, timeout=300)
        if proc.returncode != 0 or not proc.stdout:
            raise RuntimeError("eSpeak failed to speak this text.")
        x, sr = sf.read(io.BytesIO(proc.stdout), dtype="float32", always_2d=True)
        return x.mean(axis=1).astype(np.float32), sr
