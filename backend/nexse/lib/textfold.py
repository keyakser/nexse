"""Character folding for *search only*.

Nexşe never changes what a contributor typed (apart from Unicode NFC
normalisation, see :func:`nfc`). Folding is used to build search keys so that
spelling variants can find each other:

* ``Sirnak`` finds ``Şırnak``, ``Hewler`` finds ``Hewlêr``
* Arabic-script variants: ي/ی/ێ, ك/ک, ه/ە/ھ/ة, ۆ/و, ڕ/ر, ڵ/ل
* Arabic diacritics (harakat) and tatweel are ignored

The folded string is stored next to the original (never instead of it).
This module has no Django dependency so it can be reused in tooling.
"""

from __future__ import annotations

import re
import unicodedata

# Letters that NFKD does not decompose but should fold for search.
_LATIN_SPECIAL = {
    "ı": "i",  # Turkish dotless i
    "İ": "i",
    "ß": "ss",
    "ø": "o",
    "đ": "d",
    "ł": "l",
    "ʿ": "",  # ayn/hamza in transliterations (Shi'a, Ma'arra)
    "ʾ": "",
    "'": "",
    "’": "",
    "‘": "",
}

# Arabic-script folding. Keys are folded onto a single representative letter.
_ARABIC_FOLD = {
    # yeh family
    "ي": "ی",
    "ى": "ی",
    "ێ": "ی",
    "ې": "ی",
    "ئ": "ی",
    # kaf
    "ك": "ک",
    # heh / ae family
    "ە": "ه",
    "ھ": "ه",
    "ة": "ه",
    "ہ": "ه",
    # waw family
    "ۆ": "و",
    "ۇ": "و",
    "ؤ": "و",
    "ۊ": "و",
    # reh with small v (Sorani ڕ)
    "ڕ": "ر",
    # lam with small v (Sorani ڵ)
    "ڵ": "ل",
    # alef family
    "أ": "ا",
    "إ": "ا",
    "آ": "ا",
    "ٱ": "ا",
    # veh / gaf variants
    "ڤ": "ف",
    "ڨ": "ف",
    "ګ": "گ",
    # Arabic-Indic and Extended Arabic-Indic digits are handled by NFKD? No:
    # they are not compatibility characters, so map them explicitly below.
}
_ARABIC_DIGITS = {chr(0x0660 + i): str(i) for i in range(10)}
_ARABIC_DIGITS.update({chr(0x06F0 + i): str(i) for i in range(10)})

_TATWEEL = "ـ"
_ZW = {"‌", "‍", "‎", "‏", "﻿"}

_SEPARATORS = re.compile(r"[\s\-_‐‑‒–—/.,;:()\[\]{}\"«»]+")


def nfc(text: str) -> str:
    """The only transformation applied to contributor text before storage."""
    return unicodedata.normalize("NFC", text)


def fold(text: str) -> str:
    """Return a search key for ``text``. Never store this *instead of* text."""
    if not text:
        return ""
    out: list[str] = []
    for ch in text:
        if ch in _LATIN_SPECIAL:
            out.append(_LATIN_SPECIAL[ch])
            continue
        if ch in _ZW or ch == _TATWEEL:
            continue
        ch = _ARABIC_FOLD.get(ch, ch)
        ch = _ARABIC_DIGITS.get(ch, ch)
        out.append(ch)
    s = unicodedata.normalize("NFKD", "".join(out))
    # Drop all combining marks: Latin diacritics and Arabic harakat (Mn).
    s = "".join(c for c in s if not unicodedata.combining(c))
    # NFKD may have decomposed Arabic letters with hamza etc. Re-fold.
    s = "".join(_ARABIC_FOLD.get(c, c) for c in unicodedata.normalize("NFC", s))
    s = s.casefold()
    s = _SEPARATORS.sub(" ", s)
    return " ".join(s.split())


def fold_key(text: str) -> str:
    """Fold and remove spaces: for exact-match grouping suggestions."""
    return fold(text).replace(" ", "")


def slugify_ascii(text: str) -> str:
    """ASCII slug from a (Latin-script) name. Empty if nothing usable."""
    s = fold(text)
    s = "".join(c if ("a" <= c <= "z" or "0" <= c <= "9") else "-" for c in s)
    s = re.sub(r"-+", "-", s).strip("-")
    return s
