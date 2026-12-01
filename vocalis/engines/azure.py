"""Microsoft Azure Speech (CLOUD, opt-in). Gives natural voices where the free models have none: Australian / Canadian / Indian /
Irish / NZ / South-African English, German, Punjabi and many more, with real speaking styles (cheerful, sad, excited...).
PRIVACY: the text you convert is SENT TO MICROSOFT. It is off unless you set VOCALIS_AZURE_KEY and VOCALIS_AZURE_REGION and
list 'azure' in VOCALIS_ENGINES (or leave engines on auto with a key present). Not tested against the live service here."""
import io
import json
import os
import urllib.request
from xml.sax.saxutils import escape

import numpy as np
import soundfile as sf

from ..options import EMOTIONS
from .base import Engine, Voice

# fallback list if the live voice list cannot be fetched (names from Microsoft's language-support page)
FALLBACK = [("en-US-JennyNeural", "Jenny", "en-US", "female"), ("en-US-GuyNeural", "Guy", "en-US", "male"),
            ("en-GB-SoniaNeural", "Sonia", "en-GB", "female"), ("en-GB-RyanNeural", "Ryan", "en-GB", "male"),
            ("en-AU-NatashaNeural", "Natasha", "en-AU", "female"), ("en-AU-WilliamNeural", "William", "en-AU", "male"),
            ("en-CA-ClaraNeural", "Clara", "en-CA", "female"), ("en-CA-LiamNeural", "Liam", "en-CA", "male"),
            ("en-IN-NeerjaNeural", "Neerja", "en-IN", "female"), ("en-IN-PrabhatNeural", "Prabhat", "en-IN", "male"),
            ("hi-IN-SwaraNeural", "Swara", "hi-IN", "female"), ("hi-IN-MadhurNeural", "Madhur", "hi-IN", "male"),
            ("de-DE-KatjaNeural", "Katja", "de-DE", "female"), ("de-DE-ConradNeural", "Conrad", "de-DE", "male"),
            ("pa-IN-VaaniNeural", "Vaani", "pa-IN", "female"), ("pa-IN-OjasNeural", "Ojas", "pa-IN", "male"),
            ("bn-IN-TanishaaNeural", "Tanishaa", "bn-IN", "female"), ("bn-IN-BashkarNeural", "Bashkar", "bn-IN", "male"),
            ("ta-IN-PallaviNeural", "Pallavi", "ta-IN", "female"), ("ta-IN-ValluvarNeural", "Valluvar", "ta-IN", "male"),
            ("te-IN-ShrutiNeural", "Shruti", "te-IN", "female"), ("te-IN-MohanNeural", "Mohan", "te-IN", "male"),
            ("mr-IN-AarohiNeural", "Aarohi", "mr-IN", "female"), ("mr-IN-ManoharNeural", "Manohar", "mr-IN", "male"),
            ("gu-IN-DhwaniNeural", "Dhwani", "gu-IN", "female"), ("gu-IN-NiranjanNeural", "Niranjan", "gu-IN", "male"),
            ("kn-IN-SapnaNeural", "Sapna", "kn-IN", "female"), ("kn-IN-GaganNeural", "Gagan", "kn-IN", "male"),
            ("ml-IN-SobhanaNeural", "Sobhana", "ml-IN", "female"), ("ml-IN-MidhunNeural", "Midhun", "ml-IN", "male"),
            ("ur-IN-GulNeural", "Gul", "ur-IN", "female"), ("ur-IN-SalmanNeural", "Salman", "ur-IN", "male")]
ACCENTS = {"en-US": "American", "en-GB": "British", "en-AU": "Australian", "en-CA": "Canadian", "en-IN": "Indian English", "hi-IN": "Indian", "bn-IN": "Indian", "ta-IN": "Indian", "te-IN": "Indian", "mr-IN": "Indian",
           "gu-IN": "Indian", "kn-IN": "Indian", "ml-IN": "Indian", "pa-IN": "Indian", "ur-IN": "Indian", "en-IE": "Irish",
           "en-NZ": "New Zealand", "en-ZA": "South African", "en-SG": "Singapore", "en-PH": "Philippine", "en-KE": "Kenyan", "en-NG": "Nigerian"}
SHOW_LOCALES = None            # None = every locale Azure returns that this app has a display name for


def _http(url: str, data: bytes | None, headers: dict, timeout: int = 60) -> bytes:        # replaced in tests
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


class AzureEngine(Engine):
    name, label = "azure", "Microsoft Azure Speech (CLOUD: text is sent to Microsoft)"
    max_chars = 900
    _cache: list | None = None

    @classmethod
    def available(cls):
        return bool(os.environ.get("VOCALIS_AZURE_KEY") and os.environ.get("VOCALIS_AZURE_REGION"))

    @staticmethod
    def _host():
        return f"https://{os.environ.get('VOCALIS_AZURE_REGION')}.tts.speech.microsoft.com"

    def _fetch(self) -> list[dict]:
        raw = _http(self._host() + "/cognitiveservices/voices/list", None, {"Ocp-Apim-Subscription-Key": os.environ["VOCALIS_AZURE_KEY"]})
        return json.loads(raw)

    def voices(self):
        from .registry import LANGUAGE_NAMES
        if AzureEngine._cache is None:
            try:
                AzureEngine._cache = [{"ShortName": v["ShortName"], "Gender": v["Gender"], "Locale": v["Locale"],
                                       "StyleList": v.get("StyleList") or [], "LocalName": v.get("LocalName") or v["ShortName"]}
                                      for v in self._fetch()]
            except Exception:
                AzureEngine._cache = [{"ShortName": n, "Gender": g.capitalize(), "Locale": l, "StyleList": [], "LocalName": lab}
                                      for n, lab, l, g in FALLBACK]
        out = []
        for v in AzureEngine._cache:
            loc = v["Locale"]
            if loc not in LANGUAGE_NAMES:
                continue
            styles = v["StyleList"]
            out.append(Voice("azure", v["ShortName"], f"{v['LocalName']} (cloud)", loc, v["Gender"].lower(),
                             "Cloud. Styles: " + ", ".join(styles[:5]) if styles else "Cloud voice", accent=ACCENTS.get(loc, ""),
                             cloud=True, meta={"styles": styles}))
        return out

    def ssml(self, text: str, voice: Voice, speed: float, emotion: str) -> str:
        rate = f"{(speed - 1) * 100:+.0f}%"
        style = EMOTIONS.get(emotion, EMOTIONS["neutral"])[6]
        body = f'<prosody rate="{rate}">{escape(text)}</prosody>'
        if style and style in (voice.meta or {}).get("styles", []):
            body = f'<mstts:express-as style="{style}">{body}</mstts:express-as>'
        return ('<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xmlns:mstts="https://www.w3.org/2001/mstts" '
                f'xml:lang="{voice.language}"><voice name="{voice.id}">{body}</voice></speak>')

    def synthesize(self, text, voice, speed, hint="", emotion="neutral"):
        data = _http(self._host() + "/cognitiveservices/v1", self.ssml(text, voice, speed, emotion).encode("utf-8"),
                     {"Ocp-Apim-Subscription-Key": os.environ["VOCALIS_AZURE_KEY"], "Content-Type": "application/ssml+xml",
                      "X-Microsoft-OutputFormat": "riff-24khz-16bit-mono-pcm", "User-Agent": "Vocalis"})
        x, sr = sf.read(io.BytesIO(data), dtype="float32", always_2d=True)
        return x.mean(axis=1).astype(np.float32), sr
