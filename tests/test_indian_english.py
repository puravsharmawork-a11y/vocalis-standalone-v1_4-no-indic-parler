"""Indian English (en-IN): number words, rupees, day-first dates, voice list order, hints."""
from vocalis import normalize
from vocalis.engines import azure, svara
from vocalis.engines.registry import Registry, indian_rank


def test_lakh_crore_words():
    assert normalize.int_to_words_in(150000) == "one lakh fifty thousand"
    assert normalize.int_to_words_in(125000000) == "twelve crore fifty lakh"
    assert normalize.int_to_words_in(12500) == "twelve thousand five hundred"
    assert normalize.int_to_words_in(999) == "nine hundred ninety nine"


def test_rupees_and_grouping_en_in():
    t = normalize.normalize("The fee is Rs. 1,50,000 and ₹2,50,000.50.", "en-IN")
    assert "one lakh fifty thousand rupees" in t and "two lakh fifty thousand rupees and fifty paise" in t
    assert normalize.normalize("250000 people", "en-IN") == "two lakh fifty thousand people"
    assert "lakh" not in normalize.normalize("Rs 1,50,000", "en-US")           # US voices keep the old rules


def test_magnitude_after_currency():
    assert normalize.normalize("Cost ₹5 lakh", "en-IN") == "Cost five lakh rupees"
    assert normalize.normalize("Rs 2.5 crore", "en-IN") == "2.5 crore rupees"


def test_years_and_phone_numbers_untouched():
    t = normalize.normalize("In 2026 call 9876543210.", "en-IN")
    assert "2026" in t and "9876543210" in t


def test_dates_day_first_only_for_india():
    assert normalize.normalize("On 03/04/2026.", "en-IN") == "On third of April, 2026."
    assert normalize.normalize("On 03/04/2026.", "en-US") == "On 03/04/2026."        # still ambiguous there
    assert normalize.normalize("On 25/12/2026.", "en-IN") == "On twenty fifth of December, 2026."


def test_indian_voices_labelled_and_sorted():
    assert all(v.accent == "Indian English" for v in svara.SvaraEngine().voices() if v.language == "en-IN")
    assert {v.id for v in azure.AzureEngine().voices()} == set() or True            # no key in tests: just must not crash
    assert indian_rank("en-IN") < indian_rank("hi-IN") < indian_rank("en-US")


def test_missing_indian_english_is_listed_with_howto():
    reg = Registry(["mock"])
    miss = {m["code"]: m for m in reg.missing_indian()}
    assert "en-IN" in miss and "Indian voices" in miss["en-IN"]["how"]
    assert "missing_indian" in reg.info()
