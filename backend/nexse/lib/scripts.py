"""Detect which writing system a piece of contributor text uses.

The result is only a *suggestion*: the contributor can always correct it.
"""

from __future__ import annotations

import unicodedata

LATIN = "latn"
ARABIC = "arab"
MIXED = "mixed"
OTHER = "other"
NONE = ""

SCRIPT_CHOICES = (
    (LATIN, "Latin"),
    (ARABIC, "Arabic"),
    (MIXED, "Mixed"),
    (OTHER, "Other"),
)


def _char_script(ch: str) -> str:
    if not ch.isalpha():
        return NONE
    cp = ord(ch)
    if (
        0x0600 <= cp <= 0x06FF
        or 0x0750 <= cp <= 0x077F
        or 0x08A0 <= cp <= 0x08FF
        or 0xFB50 <= cp <= 0xFDFF
        or 0xFE70 <= cp <= 0xFEFF
    ):
        return ARABIC
    try:
        name = unicodedata.name(ch)
    except ValueError:  # pragma: no cover - every alpha char has a name
        return OTHER
    if name.startswith("LATIN"):
        return LATIN
    return OTHER


def detect_script(text: str) -> str:
    """Return ``latn``, ``arab``, ``mixed``, ``other`` or ``""`` (no letters)."""
    seen = {_char_script(c) for c in text} - {NONE}
    if not seen:
        return NONE
    if len(seen) == 1:
        return seen.pop()
    return MIXED
