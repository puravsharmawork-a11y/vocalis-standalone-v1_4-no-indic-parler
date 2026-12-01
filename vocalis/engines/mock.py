import numpy as np

from .base import Engine, Voice


class MockEngine(Engine):
    """Instant test tone. Lets you test everything with no model download."""
    name, label = "mock", "Test tone (no speech)"

    @classmethod
    def available(cls):
        return True

    def voices(self):
        langs = ["en-US", "en-GB", "hi-IN"]
        return [Voice("mock", f"tone_{l}_{g[0]}", f"Test tone ({g})", l, g, "Not speech")
                for l in langs for g in ("female", "male")]

    def synthesize(self, text, voice, speed, hint="", emotion="neutral"):
        sr = 24000
        seconds = max(0.6, len(text) / 14 / max(speed, 0.1))
        t = np.linspace(0, seconds, int(sr * seconds), endpoint=False)
        freq = 220.0 if voice.gender == "male" else 330.0
        wobble = 0.5 + 0.5 * np.sin(2 * np.pi * 3 * t)
        return (0.25 * wobble * np.sin(2 * np.pi * freq * t)).astype("float32"), sr
