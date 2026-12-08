import pytest

from nexse.lib.scripts import ARABIC, LATIN, MIXED, NONE, OTHER, detect_script


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Hewlêr", LATIN),
        ("ھەولێر", ARABIC),
        ("ﻻ", ARABIC),  # presentation form
        ("Hewlêr ھەولێر", MIXED),
        ("Ереван", OTHER),
        ("123 ...", NONE),
        ("", NONE),
    ],
)
def test_detect_script(text, expected):
    assert detect_script(text) == expected
