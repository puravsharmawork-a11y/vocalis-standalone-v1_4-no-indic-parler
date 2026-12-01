"""svara-TTS v1 (Kenpath, Apache-2.0): 19 Indian languages (Hindi, Bengali, Marathi, Telugu, Tamil, ... plus Indian English)
with emotion tags (<happy> <sad> <anger> <fear> <clear>).

UNTESTED HERE: written from the official inference code (github.com/Kenpath/svara-tts-inference) and model card, but the model
could not be downloaded in the build sandbox. It is a 3.3B-parameter model: about 7 GB in bf16 on a GPU, about 13 GB of RAM in
float32 on a CPU, and slow without a GPU. Judge the sound by listening (see: python -m vocalis bakeoff)."""
import importlib.util

import numpy as np

from .. import dsp
from .base import Engine, Voice

MODEL = "kenpath/svara-tts-v1"
SNAC_MODEL = "hubertsiuzdak/snac_24khz"
# code -> (BCP-47 language, name used in the model's speaker id "<name> (Male|Female)")
LANGS = {"hi": ("hi-IN", "Hindi"), "bn": ("bn-IN", "Bengali"), "mr": ("mr-IN", "Marathi"), "te": ("te-IN", "Telugu"),
         "kn": ("kn-IN", "Kannada"), "bh": ("bh-IN", "Bhojpuri"), "mag": ("mag-IN", "Magahi"),
         "hne": ("hne-IN", "Chhattisgarhi"), "mai": ("mai-IN", "Maithili"), "as": ("as-IN", "Assamese"),
         "brx": ("brx-IN", "Bodo"), "doi": ("doi-IN", "Dogri"), "gu": ("gu-IN", "Gujarati"), "ml": ("ml-IN", "Malayalam"),
         "pa": ("pa-IN", "Punjabi"), "ta": ("ta-IN", "Tamil"), "en": ("en-IN", "English (Indian)"), "ne": ("ne-NP", "Nepali"),
         "sa": ("sa-IN", "Sanskrit")}
# our emotion names -> the model's end-of-sentence tag ("" = none). The model has only these five tags.
TAGS = {"happy": "<happy>", "excited": "<happy>", "motivational": "<happy>", "sad": "<sad>", "empathetic": "<sad>",
        "fearful": "<fear>", "angry": "<anger>"}
BOS, END_OF_SPEECH, START_OF_HUMAN, END_OF_HUMAN, START_OF_AI, START_OF_SPEECH, END_OF_TURN, AUDIO = (
    128000, 128258, 128259, 128260, 128261, 128257, 128009, 156939)
AUDIO_START = 128256 + 10          # first audio token; 7 tokens per frame, each in its own 4096-wide band


def tokens_to_codes(tokens) -> list[int]:
    """Generated token ids -> flat SNAC codes (multiple of 7). Mirrors the official SvaraMapper."""
    codes: list[int] = []
    for t in tokens:
        t = int(t)
        if t == END_OF_SPEECH:
            break
        code = t - AUDIO_START - (len(codes) % 7) * 4096
        if 0 < code < 4096:
            codes.append(code)
    return codes[: len(codes) // 7 * 7]


def build_prompt_ids(text_ids: list[int]) -> list[int]:
    return [BOS, START_OF_HUMAN, AUDIO, *text_ids, END_OF_HUMAN, END_OF_TURN, START_OF_AI, START_OF_SPEECH]


class SvaraEngine(Engine):
    name, label = "svara", "svara-TTS (19 Indian languages, emotion tags, heavy 3.3B model)"
    max_chars = 200                  # the official code chunks at 200 characters

    def __init__(self):
        self._tok = self._model = self._snac = None
        self._device = "cpu"

    @classmethod
    def available(cls):
        return all(importlib.util.find_spec(m) for m in ("torch", "transformers", "snac"))

    def voices(self):
        out = []
        for code, (lang, label) in LANGS.items():
            for g in ("female", "male"):
                out.append(Voice("svara", f"{code}_{g}", f"{label} ({g.title()}) - svara", lang, g,
                                 "Open model, emotion tags. Heavy: GPU recommended. Untested - judge by ear",
                                 accent="Indian English" if lang == "en-IN" else "Indian"))
        return out

    def _load(self):
        if self._model is None:
            import torch
            from snac import SNAC
            from transformers import AutoModelForCausalLM, AutoTokenizer

            self._device = "cuda" if torch.cuda.is_available() else "cpu"
            dtype = torch.bfloat16 if self._device == "cuda" else torch.float32
            self._tok = AutoTokenizer.from_pretrained(MODEL)
            self._model = AutoModelForCausalLM.from_pretrained(MODEL, torch_dtype=dtype).to(self._device).eval()
            self._snac = SNAC.from_pretrained(SNAC_MODEL).eval().to(self._device)

    def synthesize(self, text, voice, speed, hint="", emotion="neutral"):
        import torch

        self._load()
        code, gender = voice.id.split("_")
        speaker = f"{LANGS[code][1]} ({gender.title()})"
        tag = TAGS.get(emotion, "")
        prompt = f"{speaker}: {text}" + (f" {tag}" if tag else "")
        text_ids = self._tok(prompt, add_special_tokens=False).input_ids
        ids = torch.tensor([build_prompt_ids(text_ids)], device=self._device)
        with torch.inference_mode():
            gen = self._model.generate(ids, max_new_tokens=2048, do_sample=True, temperature=0.75, top_p=0.9, top_k=40,
                                       repetition_penalty=1.1, eos_token_id=END_OF_SPEECH)
        codes = tokens_to_codes(gen[0][ids.shape[1]:].tolist())
        if len(codes) < 7:
            raise RuntimeError("svara produced no audio for this sentence")
        t = torch.tensor(codes, dtype=torch.int32, device=self._device).view(-1, 7)
        layers = [t[:, 0].reshape(1, -1), t[:, [1, 4]].reshape(1, -1), t[:, [2, 3, 5, 6]].reshape(1, -1)]
        with torch.inference_mode():
            audio = self._snac.decode(layers)
        x = audio.detach().float().cpu().numpy().reshape(-1).astype(np.float32)
        if abs(speed - 1.0) > 0.02:                       # the model has no speed knob
            x = dsp.time_stretch(x, speed)
        return x, 24000
