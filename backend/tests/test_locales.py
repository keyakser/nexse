"""All UI locale files have the same keys and placeholders."""

import json
import re

import pytest
from django.conf import settings

LOCALES = settings.REPO_DIR / "locales"
PLACEHOLDER = "[TRANSLATION_NEEDED]"

# locales/ is not copied into the backend Docker image; CI runs these on the checkout.
pytestmark = pytest.mark.skipif(not LOCALES.exists(), reason="locales/ not available")


def load(code):
    return json.loads((LOCALES / f"{code}.json").read_text(encoding="utf-8"))


def test_same_keys_everywhere():
    en = load("en")
    for path in LOCALES.glob("*.json"):
        assert set(json.loads(path.read_text(encoding="utf-8"))) == set(en), path.name


def test_english_and_turkish_complete_with_same_arguments():
    en, tr = load("en"), load("tr")
    for key, value in en.items():
        assert PLACEHOLDER not in value and PLACEHOLDER not in tr[key]
        assert set(re.findall(r"{(\w+)}", value)) == set(re.findall(r"{(\w+)}", tr[key])), key


def test_every_ui_language_has_a_file():
    for code, _ in settings.LANGUAGES:
        assert (LOCALES / f"{code}.json").exists()
