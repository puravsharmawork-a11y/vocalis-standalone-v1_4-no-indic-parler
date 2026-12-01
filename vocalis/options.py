"""All user-facing controls in one place, with the limits from the requirements document,
plus the presets (narration style, voice age, tone, emotion).

HONEST NOTE: Kokoro / eSpeak have no real "emotion" or "age" switches. The presets approximate them by
adjusting speed, pitch, pauses and EQ."""
from dataclasses import dataclass, field

LIMITS = dict(speed=(0.75, 1.5), pitch=(-12.0, 12.0), gain=(-12.0, 12.0), pause=(0.1, 3.0), eq=(-12.0, 12.0))
FORMATS = ("mp3", "wav", "flac", "ogg", "lpf")      # lpf = W3C audiobook package (MP3 audio inside a ZIP-based .lpf)
LEVELS = ("off", "light", "medium", "strong")

# name -> (speed_mult, pitch_semitones, sentence_pause_add, paragraph_pause_add, bass, mid, treble)
STYLES = {"custom": (1, 0, 0, 0, 0, 0, 0),
          "story": (0.95, 0, 0.10, 0.35, 1, 0, 0),         # slower, longer pauses, warmer
          "teaching": (0.92, 0, 0.15, 0.20, 0, 1, 0),      # slow and clear, a little presence
          "explaining": (1.0, 0, 0.0, 0.0, 0, 0, 0)}
AGES = {"adult": (1, 0, 0, 0, 0), "kid": (1.05, 3.0, 0, 0, 1), "young": (1.0, 1.0, 0, 0, 0.5),
        "old": (0.93, -2.0, 0, 0, -2)}                      # speed_mult, pitch, bass, mid, treble
TONES = {"neutral": (1, 0, 0, 0, 0), "warm": (1, 0, 2, 0, -1.5), "formal": (0.97, 0, 0, 1.5, 0),
         "expressive": (1.0, 0.5, 0, 0, 1)}
# name -> (speed_mult, pitch_semitones, bass_dB, mid_dB, treble_dB, pause_mult, azure_style, chatterbox_exaggeration)
EMOTIONS = {"neutral": (1.00, 0.0, 0, 0, 0, 1.0, None, 0.5),
            "calm": (0.93, -0.5, 0, 0, 0, 1.1, "calm", 0.35),
            "happy": (1.06, 1.0, 0, 0, 1, 1.0, "cheerful", 0.7),
            "sad": (0.88, -1.5, 0, 0, -1.5, 1.2, "sad", 0.6),
            "excited": (1.12, 1.5, 0, 0, 1.5, 0.8, "excited", 0.9),
            "empathetic": (0.93, -0.5, 1, 0, -0.5, 1.2, "empathetic", 0.55),
            "serious": (0.96, -1.0, 1, 0, 0, 1.0, "serious", 0.5),
            "curious": (1.00, 1.2, 0, 0.5, 0.5, 1.0, None, 0.65),
            "fearful": (1.10, 1.0, 0, 0, 0.5, 0.8, "fearful", 0.85),
            "angry": (1.08, 0.5, 1, 0.5, 1, 0.85, "angry", 0.9),
            "storytelling": (0.95, 0.0, 1, 0, 0, 1.3, "narration-relaxed", 0.6),
            "motivational": (1.05, 0.5, 0.5, 1, 0.5, 0.9, "hopeful", 0.8)}


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


@dataclass
class Options:
    voice: str = ""
    speed: float = 1.0
    pitch: float = 0.0
    gain_db: float = 0.0
    sentence_pause: float = 0.35
    paragraph_pause: float = 0.8
    title_pause: float = 1.5
    normalize: bool = True
    compress: str = "off"
    eq_bass: float = 0.0
    eq_mid: float = 0.0
    eq_treble: float = 0.0
    deess: str = "off"
    denoise: str = "off"
    fade_in_ms: float = 50.0
    fade_out_ms: float = 400.0
    channels: str = "mono"
    fmt: str = "mp3"
    profile: str = "lead"
    translate: str = "auto"
    style: str = "custom"
    age: str = "adult"
    tone: str = "neutral"
    emotion: str = "neutral"
    pronunciation: list = field(default_factory=list)
    turn_pause: float = 0.5
    smart_normalize: bool = True
    keep_citations: bool = False
    checkpoint: bool = False
    master: bool = False
    quote_voice: str = ""
    speakers: dict = field(default_factory=dict)      # name -> {"voice": key, "pitch": st, "speed": x}
    dialogue: bool = False
    url_mode: str = "full"                             # how links and e-mail addresses are read: full | domain | skip
    silent_symbols: bool = True                        # brackets, braces and markup characters are not spoken

    @property
    def audio_fmt(self) -> str:
        """The real audio encoding: LPF packages MP3 audio."""
        return "mp3" if self.fmt == "lpf" else self.fmt

    def validated(self) -> "Options":
        L = LIMITS
        self.speed = clamp(float(self.speed), *L["speed"])
        self.pitch = clamp(float(self.pitch), *L["pitch"])
        self.gain_db = clamp(float(self.gain_db), *L["gain"])
        for n in ("sentence_pause", "paragraph_pause", "title_pause", "turn_pause"):
            setattr(self, n, clamp(float(getattr(self, n)), *L["pause"]))
        for n in ("eq_bass", "eq_mid", "eq_treble"):
            setattr(self, n, clamp(float(getattr(self, n)), *L["eq"]))
        self.fade_in_ms = clamp(float(self.fade_in_ms), 0, 2000)
        self.fade_out_ms = clamp(float(self.fade_out_ms), 0, 5000)
        if self.fmt not in FORMATS:
            raise ValueError("Choose MP3, WAV, FLAC, OGG or LPF.")
        if self.url_mode not in ("full", "domain", "skip"):
            raise ValueError("Choose how to read links: full, domain or skip.")
        if self.channels not in ("mono", "stereo"):
            raise ValueError("Choose mono or stereo.")
        for n in ("compress", "deess", "denoise"):
            if getattr(self, n) not in LEVELS:
                raise ValueError(f"Invalid value for {n}.")
        for n, table in (("style", STYLES), ("age", AGES), ("tone", TONES), ("emotion", EMOTIONS)):
            if getattr(self, n) not in table:
                raise ValueError(f"Invalid value for {n}.")
        return self


@dataclass
class Effective:
    """What is actually applied after the presets are merged in."""
    speed: float
    pitch: float
    sentence_pause: float
    paragraph_pause: float
    title_pause: float
    eq: tuple
    hint: str
    speed_base: float = 1.0       # speed/pitch WITHOUT the passage emotion (per-sentence emotions are added on top)
    pitch_base: float = 0.0


def resolve(o: Options) -> Effective:
    st, age, tone, emo = STYLES[o.style], AGES[o.age], TONES[o.tone], EMOTIONS[o.emotion]
    speed_base = o.speed * st[0] * age[0] * tone[0]
    pitch_base = o.pitch + st[1] + age[1] + tone[1]
    speed = speed_base * emo[0]
    pitch = pitch_base + emo[1]
    eq = (o.eq_bass + st[4] + age[2] + tone[2] + emo[2],
          o.eq_mid + st[5] + age[3] + tone[3] + emo[3],
          o.eq_treble + st[6] + age[4] + tone[4] + emo[4])
    hint = ", ".join(x for x in (o.style if o.style != "custom" else "", o.age if o.age != "adult" else "",
                                 o.tone if o.tone != "neutral" else "", o.emotion if o.emotion != "neutral" else "") if x)
    return Effective(speed=clamp(speed, 0.5, 2.0),            # engines accept a wider range than the sliders
                     pitch=clamp(pitch, -12.0, 12.0),
                     sentence_pause=clamp(o.sentence_pause + st[2], *LIMITS["pause"]),
                     paragraph_pause=clamp(o.paragraph_pause + st[3], *LIMITS["pause"]),
                     title_pause=o.title_pause, eq=tuple(clamp(v, -12, 12) for v in eq), hint=hint,
                     speed_base=clamp(speed_base, 0.5, 2.0), pitch_base=clamp(pitch_base, -12.0, 12.0))


def from_form(d: dict) -> Options:
    def f(k, default, cast=float):
        v = d.get(k)
        if v in (None, ""):
            return default
        try:
            return cast(v) if cast is not bool else str(v).lower() in ("1", "true", "on", "yes")
        except ValueError:
            raise ValueError(f"Invalid value for {k}.")
    o = Options(voice=str(d.get("voice", "")), speed=f("speed", 1.0), pitch=f("pitch", 0.0), gain_db=f("gain_db", 0.0),
                sentence_pause=f("sentence_pause", 0.35), paragraph_pause=f("paragraph_pause", 0.8),
                title_pause=f("title_pause", 1.5), normalize=f("normalize", True, bool), compress=str(d.get("compress") or "off"),
                eq_bass=f("eq_bass", 0.0), eq_mid=f("eq_mid", 0.0), eq_treble=f("eq_treble", 0.0),
                deess=str(d.get("deess") or "off"), denoise=str(d.get("denoise") or "off"),
                fade_in_ms=f("fade_in_ms", 50.0), fade_out_ms=f("fade_out_ms", 400.0),
                channels=str(d.get("channels") or "mono"), fmt=str(d.get("format") or d.get("fmt") or "mp3"),
                profile=str(d.get("profile") or "lead"), translate=str(d.get("translate") or "auto"),
                style=str(d.get("style") or "custom"), age=str(d.get("age") or "adult"),
                tone=str(d.get("tone") or "neutral"), emotion=str(d.get("emotion") or "neutral"),
                turn_pause=f("turn_pause", 0.5), smart_normalize=f("smart_normalize", True, bool),
                keep_citations=f("keep_citations", False, bool), checkpoint=f("checkpoint", False, bool),
                master=f("master", False, bool), quote_voice=str(d.get("quote_voice") or ""),
                dialogue=f("dialogue", False, bool), url_mode=str(d.get("url_mode") or "full"),
                silent_symbols=f("silent_symbols", True, bool))
    sp = d.get("speakers")
    if sp:
        import json
        try:
            o.speakers = json.loads(sp) if isinstance(sp, str) else dict(sp)
            if not isinstance(o.speakers, dict):
                raise ValueError
        except ValueError:
            raise ValueError("The speakers list could not be read.")
    return o.validated()
