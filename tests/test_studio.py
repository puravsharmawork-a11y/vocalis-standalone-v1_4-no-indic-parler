import io
import json
import zipfile

import numpy as np

from vocalis import book, checkpoint, dialogue, documents, id3, markup, normalize, options, pipeline
from vocalis.engines import get_registry
from vocalis.verifier import mp3_bitrates

V = "mock:tone_en-US_f"
M = "mock:tone_en-US_m"


def spy(monkeypatch):
    calls = []
    eng = get_registry().engines["mock"]
    orig = eng.synthesize

    def f(text, voice, speed, hint="", emotion="neutral"):
        calls.append(dict(text=text, voice=voice.id, speed=round(speed, 3), emotion=emotion))
        return orig(text, voice, speed, hint, emotion)
    monkeypatch.setattr(eng, "synthesize", f)
    return calls


def build(text, audiobook=False, meta=None, line_mode=False, **form):
    o = options.from_form(dict(voice=V, **form))
    return pipeline.make_spec(documents.text_to_blocks(text, line_mode=line_mode), o, meta, audiobook)


def test_per_sentence_emotion_changes_speed_and_is_sent_to_engine(monkeypatch):
    calls = spy(monkeypatch)
    pipeline.run(build("[excited] What a great day this is! [sad] But it did not last long. [neutral] Then it rained."))
    by = {c["emotion"]: c["speed"] for c in calls}
    assert by["excited"] > by["neutral"] > by["sad"]


def test_all_nine_requested_emotions_exist():
    for e in ("happy", "sad", "excited", "empathetic", "serious", "curious", "fearful", "storytelling", "motivational"):
        assert e in options.EMOTIONS


def test_ssml_break_prosody_emphasis(monkeypatch):
    calls = spy(monkeypatch)
    out = pipeline.run(build('<speak>This is normal text here. <break time="2s"/> <prosody rate="slow">This is slow text here.</prosody></speak>'))
    sp = {c["text"][:7]: c["speed"] for c in calls}
    assert sp["This is"] and min(c["speed"] for c in calls) < 0.9
    plain = pipeline.run(build("This is normal text here. This is slow text here."))
    assert out.audio_seconds - plain.audio_seconds > 1.5            # the 2 s break is audible as extra length


def test_bad_ssml_gives_friendly_error():
    import pytest
    with pytest.raises(ValueError, match="SSML"):
        pipeline.run(build("<speak>unclosed <prosody>tag</speak>"))


def test_dialogue_voices_and_interruption(monkeypatch):
    calls = spy(monkeypatch)
    script = "Host: Welcome to the show today, everyone.\nGuest: Thanks for having me on the show.\nHost: Tell us about your new book--\nGuest: Gladly, it is about computers."
    spec = build(script, line_mode=True, dialogue="1", speakers=json.dumps({"Host": {"voice": V}, "Guest": {"voice": M, "pitch": -2}}))
    out = pipeline.run(spec)
    voices = [c["voice"] for c in calls]
    assert voices == ["tone_en-US_f", "tone_en-US_m", "tone_en-US_f", "tone_en-US_m"]
    assert out.passed
    single = pipeline.run(build(script.replace("--", "."), line_mode=True, dialogue="1", speakers=json.dumps({"Host": {"voice": V}, "Guest": {"voice": M}})))
    assert out.audio_seconds < single.audio_seconds                      # the interruption overlaps, so it is shorter


def test_speaker_detection():
    blocks, found = dialogue.parse(documents.text_to_blocks("Anna: Hello there.\nBen: Hi Anna.\nAnna: Bye.", line_mode=True))
    assert found == {"Anna": 2, "Ben": 1} and blocks[0].speaker == "Anna" and blocks[0].text == "Hello there."


def test_quote_voice_for_dialogue_in_prose(monkeypatch):
    calls = spy(monkeypatch)
    pipeline.run(build('She smiled and said, "I will see you tomorrow at noon," and then she left the room quietly.', quote_voice=M))
    assert {c["voice"] for c in calls} == {"tone_en-US_f", "tone_en-US_m"}


def test_smart_normalisation_and_scan():
    t = normalize.normalize_en("ICSE fee is Rs. 1,250 on 2026-11-14; H2SO4 and x^2 + 3 = 7 over 5 km.")
    assert "I C S E" in t and "one thousand two hundred fifty rupees" in t and "November fourteenth, 2026" in t
    assert "H two S O four" in t and "x squared plus 3 equals 7" in t and "5 kilometers" in t
    kinds = {c["kind"] for c in normalize.scan("Dr. Nguyen paid $5 for H2O on 2026-01-02 using ICSE and 5 km.")}
    assert {"possible name", "currency", "chemical formula", "date", "acronym", "unit"} <= kinds
    assert normalize.normalize("ICSE", "hi-IN") == "ICSE"                 # other languages untouched


def test_citations_are_removed():
    cleaned = documents.strip_citations([documents.Block("p", "Memory is fast.[12] Really[a] fast.\u00b2")])
    assert cleaned[0].text == "Memory is fast. Really fast."


def test_id3_tags_are_written_to_audiobook_mp3s():
    spec = build("Chapter 1: Memory\n\nMemory stores data. It is fast.\n\nChapter 2: Programs\n\nPrograms run on computers.",
                 audiobook=True, meta=book.Meta(title="Computer Basics", author="A. Rao", year="2026"))
    out = pipeline.run(spec)
    z = zipfile.ZipFile(io.BytesIO(out.data))
    raw = z.read("Chapter 1_ Memory.mp3")
    assert raw[:3] == b"ID3" and "Computer Basics".encode("utf-16-le") in raw[:400]
    assert mp3_bitrates(raw) == {192}
    assert {"Bookmarks.txt", "metadata.json", "QC_report.html", "_report.txt"} <= set(z.namelist())
    assert "Chapter 1_ Memory" in z.read("Bookmarks.txt").decode() and "PASS" in z.read("QC_report.html").decode()


def test_master_file_with_chapter_bookmarks():
    spec = build("Chapter 1: Memory\n\nMemory stores data. It is fast.\n\nChapter 2: Programs\n\nPrograms run on computers.",
                 audiobook=True, meta=book.Meta(title="CB", author="A"), master="1")
    out = pipeline.run(spec)
    z = zipfile.ZipFile(io.BytesIO(out.data))
    name = next(n for n in z.namelist() if "Master" in n)
    raw = z.read(name)
    assert b"CHAP" in raw and b"CTOC" in raw and mp3_bitrates(raw) == {192}


def test_checkpoint_resume_and_cleanup(monkeypatch):
    text = "Chapter 1: One\n\nThe first chapter has some words in it.\n\nChapter 2: Two\n\nThe second chapter has other words."
    calls = spy(monkeypatch)
    spec = build(text, audiobook=True, meta=book.Meta(title="T"), checkpoint="1", include_preview="0")
    state = {"n": 0}
    eng = get_registry().engines["mock"]
    real = eng.synthesize

    def flaky(text, voice, speed, hint="", emotion="neutral"):
        if "second chapter" in text and state["n"] == 0:
            state["n"] += 1
            raise ValueError("simulated crash")                   # ValueError = no retry: the job fails after chapter 1 was saved
        return real(text, voice, speed, hint, emotion)
    monkeypatch.setattr(eng, "synthesize", flaky)
    import pytest
    with pytest.raises(ValueError):
        pipeline.run(spec)
    assert list(checkpoint._root().glob("*/*.json"))                 # progress is on disk
    n_before = len(calls)
    out = pipeline.run(build(text, audiobook=True, meta=book.Meta(title="T"), checkpoint="1", include_preview="0"))
    assert any("restored" in n for n in out.notes)
    assert not checkpoint._root().exists() or not list(checkpoint._root().glob("*/*"))     # cleaned up after success


def test_engine_retry_recovers_from_a_temporary_failure(monkeypatch):
    eng = get_registry().engines["mock"]
    real = eng.synthesize
    state = {"n": 0}

    def flaky(text, voice, speed, hint="", emotion="neutral"):
        state["n"] += 1
        if state["n"] == 1:
            raise RuntimeError("temporary glitch")
        return real(text, voice, speed, hint, emotion)
    monkeypatch.setattr(eng, "synthesize", flaky)
    assert pipeline.run(build("A short sentence that should still work after a retry.")).passed


def test_acx_profile_silence_matches_acx_rules():
    out = pipeline.run(build("A sentence long enough to measure the silence properly in this file.", profile="acx"))
    m = out.files[0].report.metrics
    assert 0.5 <= m["start_silence_s"] <= 1.0 and 1.0 <= m["end_silence_s"] <= 5.0 and out.passed


def test_azure_ssml_uses_style_only_when_voice_supports_it(monkeypatch):
    from vocalis.engines import azure
    from vocalis.engines.base import Voice
    eng = azure.AzureEngine()
    v_style = Voice("azure", "en-GB-RyanNeural", "Ryan", "en-GB", "male", meta={"styles": ["cheerful", "sad"]})
    v_plain = Voice("azure", "en-AU-WilliamNeural", "William", "en-AU", "male", meta={"styles": []})
    assert 'style="sad"' in eng.ssml("Hello & welcome", v_style, 0.9, "sad") and "Hello &amp; welcome" in eng.ssml("Hello & welcome", v_style, 0.9, "sad")
    assert "express-as" not in eng.ssml("Hello", v_plain, 1.0, "sad") and 'rate="-10%"' in eng.ssml("x", v_plain, 0.9, "neutral")
    # live-call plumbing with a fake service
    import io, numpy as np, soundfile as sf
    def fake(url, data, headers, timeout=60):
        if url.endswith("/voices/list"):
            return json.dumps([{"ShortName": "en-AU-NatashaNeural", "Gender": "Female", "Locale": "en-AU", "LocalName": "Natasha"}]).encode()
        b = io.BytesIO(); sf.write(b, 0.2 * np.sin(np.linspace(0, 900, 24000)).astype("float32"), 24000, format="WAV", subtype="PCM_16"); return b.getvalue()
    monkeypatch.setattr(azure, "_http", fake)
    monkeypatch.setenv("VOCALIS_AZURE_KEY", "k"); monkeypatch.setenv("VOCALIS_AZURE_REGION", "eastus")
    azure.AzureEngine._cache = None
    vs = azure.AzureEngine().voices()
    assert vs[0].accent == "Australian" and vs[0].cloud and vs[0].language == "en-AU"
    audio, sr = azure.AzureEngine().synthesize("Hi there", vs[0], 1.0)
    assert sr == 24000 and len(audio) == 24000
    azure.AzureEngine._cache = None
