import unicodedata

import pytest

from nexse.lib.textfold import fold, fold_key, nfc, slugify_ascii


@pytest.mark.parametrize(
    ("query", "stored"),
    [
        ("Sirnak", "Şırnak"),
        ("sirnak", "ŞIRNAK"),
        ("Hewler", "Hewlêr"),
        ("Diyarbakir", "Diyarbakır"),
        ("Istanbul", "İstanbul"),
        ("Hakkari", "Hakkâri"),
        ("Igdir", "Iğdır"),
        ("Qamislo", "Qamişlo"),
        ("Kirmasan", "Kirmaşan"),
        ("Dara", "Dar'a"),
    ],
)
def test_latin_variants_fold_together(query, stored):
    assert fold(query) == fold(stored)


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("ي", "ی"),
        ("ێ", "ی"),
        ("ى", "ی"),
        ("ك", "ک"),
        ("ه", "ە"),
        ("ھ", "ە"),
        ("ة", "ه"),
        ("ۆ", "و"),
        ("ڕ", "ر"),
        ("ڵ", "ل"),
        ("أ", "ا"),
        ("إ", "آ"),
    ],
)
def test_arabic_variants_fold_together(a, b):
    assert fold(a) == fold(b)


def test_arabic_harakat_tatweel_and_zwnj_ignored():
    assert fold("كَتَبَ") == fold("کتب")
    assert fold("کـــتب") == fold("کتب")
    assert fold("می‌روم") == fold("میروم")


def test_arabic_indic_digits():
    assert fold("٣") == "3"
    assert fold("۴") == "4"


def test_separators_and_case():
    assert fold("  Al-Sulaimaniyah ") == "al sulaimaniyah"
    assert fold("Ayn al-Arab / Kobanî") == "ayn al arab kobani"


def test_empty():
    assert fold("") == ""
    assert fold_key("") == ""
    assert slugify_ascii("") == ""


def test_fold_key_removes_spaces():
    assert fold_key("Tell Abyad") == "tellabyad"


def test_slugify_ascii():
    assert slugify_ascii("Şanlıurfa") == "sanliurfa"
    assert slugify_ascii("Dar'a") == "dara"
    assert slugify_ascii("Ain Al Arab") == "ain-al-arab"
    assert slugify_ascii("محافظة") == ""


def test_nfc_only_normalises():
    decomposed = "Hewlêr"
    assert nfc(decomposed) == "Hewlêr"
    assert unicodedata.is_normalized("NFC", nfc(decomposed))
    # Spelling is data: nfc never changes letters or case.
    assert nfc("hEwLer ك") == "hEwLer ك"
