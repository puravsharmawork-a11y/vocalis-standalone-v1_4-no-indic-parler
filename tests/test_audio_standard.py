import dataclasses

import numpy as np

from vocalis import options, pipeline
from vocalis.documents import text_to_blocks
from vocalis.standards import LEAD, ACX
from vocalis.verifier import analyze, mp3_bitrates

TEXT = "This is a sentence that is long enough to make a few seconds of audio. " * 6
V = "mock:tone_en-US_f"


def run(text=TEXT, std="lead", **kw):
    form = dict(voice=V, profile=std, **kw)
    o = options.from_form(form)
    spec = pipeline.make_spec(text_to_blocks(text), o, None, False)
    return pipeline.run(spec)


def test_mp3_meets_lead_standard():
    out = run()
    assert out.passed, out.reports[0].to_text()
    m = out.reports[0].metrics
    assert m["sample_rate"] == 44100 and m["channels"] == 1
    assert -18 <= m["lufs"] <= -16 and m["true_peak_db"] <= -3
    assert mp3_bitrates(out.data) == {192}


def test_all_formats_and_acx_profile():
    for fmt in ("wav", "flac", "ogg", "mp3"):
        out = run(format=fmt, std="acx")
        assert out.passed or fmt == "ogg", out.reports[0].to_text()
    assert -23 <= run(std="acx").reports[0].metrics["rms_db"] <= -18


def test_stereo_is_consistent_and_loudness_correct():
    out = run(channels="stereo", format="mp3")
    assert out.passed, out.reports[0].to_text()
    assert out.reports[0].metrics["channels"] == 2
    assert -18 <= out.reports[0].metrics["lufs"] <= -16     # measured as true stereo, not mono


def test_effects_run_and_still_pass_the_standard():
    out = run(compress="medium", deess="strong", denoise="light", eq_bass="3", eq_treble="-3",
              pitch="2", style="story", emotion="calm", age="old", fade_in_ms="100", fade_out_ms="800")
    assert out.passed, out.reports[0].to_text()


def test_gain_slider_moves_level_and_manual_mode():
    base = run().reports[0].metrics["lufs"]
    louder = run(gain_db="3").reports[0].metrics["lufs"]
    assert abs((louder - base) - 3) < 0.5                   # target shifts by the gain (may leave the standard range)
    manual = run(normalize="false", gain_db="0")
    assert manual.reports[0].metrics["true_peak_db"] <= -3  # limiter still protects the peak


def test_pause_controls_change_length():
    short = run("The first long sentence is here. The second long sentence is here. The third long sentence is here.\n\nThe fourth long sentence is here. The fifth long sentence is here.", sentence_pause="0.1", paragraph_pause="0.1")
    long = run("The first long sentence is here. The second long sentence is here. The third long sentence is here.\n\nThe fourth long sentence is here. The fifth long sentence is here.", sentence_pause="1.5", paragraph_pause="3.0")
    assert long.audio_seconds - short.audio_seconds > 6


def test_verifier_catches_bad_files_and_clipping():
    import io, soundfile as sf
    x = (1.5 * np.sin(np.linspace(0, 2000, 24000 * 3))).clip(-1, 1).astype("float32")
    b = io.BytesIO(); sf.write(b, x, 24000, format="WAV", subtype="PCM_16")
    r = analyze(b.getvalue(), LEAD)
    failed = {c.name for c in r.checks if c.status == "FAIL"}
    assert not r.passed
    assert {"Sample rate", "Integrated loudness (LUFS)", "True peak", "Silence at start", "Silence at end", "Clipping / distortion"} <= failed


def test_limits_are_enforced():
    import pytest
    o = options.from_form(dict(voice=V, speed="9", pitch="-40", gain_db="99", sentence_pause="0", paragraph_pause="99"))
    assert o.speed == 1.5 and o.pitch == -12 and o.gain_db == 12 and o.sentence_pause == 0.1 and o.paragraph_pause == 3.0
    with pytest.raises(ValueError):
        options.from_form(dict(voice=V, format="exe"))


def test_long_text_splits_into_parts_of_at_most_the_limit(monkeypatch):
    tiny = dataclasses.replace(LEAD, max_file_minutes=1.5)    # 90 s files
    monkeypatch.setattr("vocalis.standards.get_standard", lambda n=None: tiny)
    out = run(TEXT * 8)
    assert out.parts > 1 and out.filename.endswith(".zip")
    assert all(f.seconds / 60 <= 1.5 for f in out.files)


def test_every_effect_stays_finite_on_noisy_speech_like_audio():
    from vocalis import dsp
    rng = np.random.default_rng(1)
    sr = 44100
    t = np.arange(sr * 4) / sr
    x = (0.2 * np.sin(2 * np.pi * 180 * t) * (0.5 + 0.5 * np.sin(2 * np.pi * 3 * t)) + 0.05 * rng.standard_normal(len(t))).astype("float32")
    for y in (dsp.deess(x, sr, "light"), dsp.deess(x, sr, "strong"), dsp.compress(x, sr, "strong"), dsp.denoise(x, sr, "strong"),
              dsp.equalize(x, sr, 6, 3, -6), dsp.pitch_shift(x, sr, 3), dsp.pitch_shift(x, sr, -3)):
        assert np.isfinite(y).all() and np.abs(y).max() > 0.01
