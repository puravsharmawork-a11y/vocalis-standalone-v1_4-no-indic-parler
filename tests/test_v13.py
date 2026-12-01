"""v1.3: LPF export, link/e-mail reading, silent symbols, wider pitch range."""
import io
import json
import zipfile

import pytest

from vocalis import lpf, normalize
from vocalis.options import LIMITS, Options, from_form


def test_url_full():
    t = normalize.normalize("See https://www.example.com/page-12?id=305 now.", "en-US")
    assert "h t t p s colon slash slash w w w dot example dot com slash page dash one two question mark id equals three zero five" in t
    assert t.endswith("five now.")


def test_url_modes_and_email():
    assert normalize.normalize("Visit www.example.com/a/b today", "en-US", "domain") == "Visit example dot com today"
    assert "example" not in normalize.normalize("Visit www.example.com today", "en-US", "skip")
    e = normalize.normalize("Mail jane_doe7@mail.example.org please", "en-US")
    assert "jane underscore doe seven at mail dot example dot org" in e


def test_url_keeps_sentence_dot():
    t = normalize.normalize("Go to example.com.", "en-US")
    assert t.endswith("dot com.")


def test_quiet_symbols():
    t = normalize.quiet_symbols("The tool (called Vocalis) uses {braces}, [brackets] and *stars* # tags.")
    for ch in "(){}[]*#":
        assert ch not in t
    assert ",," not in t and ", ," not in t
    assert "Vocalis" in t and "braces" in t


def test_quiet_symbols_keeps_other_scripts():
    assert normalize.quiet_symbols("यह एक वाक्य है।") == "यह एक वाक्य है।"


def test_pitch_range():
    assert LIMITS["pitch"] == (-12.0, 12.0)
    assert from_form({"voice": "x", "pitch": "11"}).validated().pitch == 11


def test_lpf_format_option():
    o = Options(voice="x", fmt="lpf").validated()
    assert o.audio_fmt == "mp3"
    with pytest.raises(ValueError):
        Options(voice="x", url_mode="bad").validated()


def test_lpf_package_structure():
    data = lpf.build([("Chapter 1", b"ID3fake1", 61.0), ("Chapter 2", b"ID3fake2", 30.0)], title="My Book", author="A. Writer",
                     language="hi-IN", cover=b"\xff\xd8jpg")
    z = zipfile.ZipFile(io.BytesIO(data))
    names = z.namelist()
    assert "publication.json" in names and "toc.html" in names and "cover.jpg" in names
    man = json.loads(z.read("publication.json"))
    assert man["type"] == "Audiobook" and man["inLanguage"] == "hi"
    assert [r["name"] for r in man["readingOrder"]] == ["Chapter 1", "Chapter 2"]
    assert man["readingOrder"][0]["duration"] == "PT1M1S"
    assert all(r["url"] in names for r in man["readingOrder"])


# ---------------- numbers in other languages ----------------
def test_hindi_numbers():
    from vocalis import numwords as nw
    assert nw.hi_words(21) == "इक्कीस" and nw.hi_words(100) == "एक सौ"
    assert nw.hi_words(1234) == "एक हज़ार दो सौ चौंतीस"
    assert nw.hi_words(100000) == "एक लाख" and nw.hi_words(12345678).startswith("एक करोड़ तेईस लाख")
    t = normalize.normalize("कुल 1,250 रुपये और 3.5% छूट", "hi-IN")
    assert "एक हज़ार दो सौ पचास" in t and "तीन दशमलव पाँच प्रतिशत" in t and not any(c.isdigit() for c in t)


def test_other_language_numbers_and_links_untouched():
    assert "vingt-cinq" in normalize.normalize("J'ai 25 livres", "fr-FR")
    assert "trois virgule cinq" in normalize.normalize("3,5 euros", "fr-FR")
    assert "cuarenta por ciento" in normalize.normalize("40%", "es-ES")
    t = normalize.normalize("Voir www.exemple.fr/p12 et 7 pommes", "fr-FR")
    assert "www.exemple.fr/p12" in t and "sept" in t
    assert normalize.normalize("123", "xx-XX") == "123"          # unknown language: left alone


def test_phone_style_numbers_read_digit_by_digit():
    from vocalis import numwords as nw
    assert nw.speak_numbers("0123", "hi-IN") == "शून्य एक दो तीन"


# ---------------- svara engine (logic only: the model is not downloaded here) ----------------
def test_svara_token_mapping_matches_official_rule():
    from vocalis.engines import svara
    A = svara.AUDIO_START
    toks = [A + 5, A + 4096 + 6, A + 2 * 4096 + 7, A + 3 * 4096 + 8, A + 4 * 4096 + 9, A + 5 * 4096 + 10, A + 6 * 4096 + 11,
            A + 12, svara.END_OF_SPEECH, A + 99]
    assert svara.tokens_to_codes(toks) == [5, 6, 7, 8, 9, 10, 11]      # stops at end-of-speech, incomplete frame dropped


def test_svara_prompt_and_voices():
    from vocalis.engines import svara
    ids = svara.build_prompt_ids([1, 2, 3])
    assert ids[:3] == [128000, 128259, 156939] and ids[-4:] == [128260, 128009, 128261, 128257]
    e = svara.SvaraEngine()
    v = {x.id: x for x in e.voices()}
    assert len(v) == 38 and v["hi_female"].language == "hi-IN" and v["en_male"].language == "en-IN"
    assert svara.TAGS["sad"] == "<sad>" and svara.TAGS["angry"] == "<anger>"


def test_angry_emotion_exists():
    from vocalis import markup, options
    assert "angry" in options.EMOTIONS
    assert markup.EMOTION_RE.search("[angry] Get out!")


# ---------------- translation planning ----------------
def test_devanagari_voices_read_devanagari_text_as_typed():
    from vocalis import translate as tr
    assert tr.plan("यह एक वाक्य है", "mr-IN", "auto") is None
    assert tr.plan("यह एक वाक्य है", "bh-IN", "auto") is None


def test_unsupported_language_still_gives_friendly_error(monkeypatch):
    from vocalis import translate as tr
    monkeypatch.setattr(tr, "it2_available", lambda: False)
    with pytest.raises(tr.TranslateError):
        tr.plan("Hello there my friend", "ta-IN", "auto")


def test_indictrans_makes_tamil_possible(monkeypatch):
    from vocalis import translate as tr
    monkeypatch.setattr(tr, "it2_available", lambda: True)
    assert tr.plan("Hello there my friend", "ta-IN", "auto") == "en"


# ---------------- language registry + bake-off ----------------
def test_language_registry_prefers_by_order():
    from vocalis import languages as L
    from vocalis.engines.base import Voice

    class R:
        voices = {v.key: v for v in [Voice("espeak", "hi", "hi robot", "hi-IN", "male"), Voice("azure", "x", "az", "hi-IN", "female", cloud=True),
                                     Voice("svara", "hi_female", "sv", "hi-IN", "female")]}
    assert L.best_voice(R, "hi-IN") == "svara:hi_female"
    del R.voices["svara:hi_female"]
    assert L.best_voice(R, "hi-IN") == "azure:x"
    assert L.best_voice(R, "xx-XX") is None
    assert "IndicTrans2" in L.translator_for("hi-IN") and L.translator_for("fr-FR") == "Argos Translate"


def test_bakeoff_writes_blind_page(tmp_path):
    from vocalis import bakeoff
    page = bakeoff.run("hi-IN", str(tmp_path), per_engine=1, log=lambda *_: None)
    html = page.read_text(encoding="utf-8")
    assert "S01" in html and "mock" not in html.split("<script>")[0]       # engine names hidden before "Show results"
    assert (tmp_path / "KEY.json").exists() and list((tmp_path / "audio").glob("*.wav"))


def test_selftest_command_runs(capsys):
    from vocalis import cli
    assert cli.main(["selftest"]) == 0
    assert "PASS" in capsys.readouterr().out.upper()
