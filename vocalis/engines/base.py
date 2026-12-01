from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field

import numpy as np


@dataclass(frozen=True)
class Voice:
    engine: str
    id: str
    label: str
    language: str       # e.g. en-US, hi-IN
    gender: str         # female | male
    note: str = ""      # quality remark shown in the UI
    accent: str = ""    # e.g. US, UK, Australian
    cloud: bool = False # True = the text is sent to an online service
    meta: dict = field(default_factory=dict, compare=False, hash=False)   # extras (brand settings of a cloned voice)

    @property
    def key(self) -> str:
        return f"{self.engine}:{self.id}"

    def public(self) -> dict:
        d = asdict(self)
        d["key"] = self.key
        return d


class Engine(ABC):
    """Every TTS backend implements this. New engine = one new file + one line in registry.py."""

    name: str = ""
    label: str = ""
    max_chars: int = 450          # chunk size that suits the model

    @classmethod
    @abstractmethod
    def available(cls) -> bool:
        """True if the packages / programs this engine needs are installed."""

    @abstractmethod
    def voices(self) -> list[Voice]: ...

    @abstractmethod
    def synthesize(self, text: str, voice: Voice, speed: float, hint: str = "", emotion: str = "neutral") -> tuple[np.ndarray, int]:
        """Return (mono float32 samples, sample_rate)."""
