"""Place names in the UI languages from Wikidata labels (no Django imports).

Only *existing* labels are used: nothing is translated or transliterated.
Wikidata labels are CC0. Provinces are matched by ISO 3166-2 code (exact);
districts by name inside their matched province.

* Kurdish labels (``ku`` Kurmanji, ``ckb`` Sorani, ``diq`` Zazaki) become
  PlaceName rows: auto-accepted for exact matches in the expected script,
  otherwise left pending for moderators.
* Turkish, English, Arabic and Persian labels become display names
  (``AdminUnit.display_names``), only for exact matches.
"""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field
from typing import Any

from nexse.lib.scripts import ARABIC, LATIN, detect_script
from nexse.lib.textfold import fold

SPARQL_URL = "https://query.wikidata.org/sparql?format=json"

# country -> (province class, district class)
CLASSES: dict[str, tuple[str, str]] = {
    "TR": ("Q48336", "Q1147395"),  # province / district of Turkey
    "IR": ("Q1344695", "Q137535"),  # province / county of Iran
    "IQ": ("Q841753", "Q4117798"),  # governorate / district of Iraq
    "SY": ("Q517351", "Q2915776"),  # governorate / district of Syria
}
KURDISH: dict[str, tuple[str, str]] = {"ku": ("kmr", LATIN), "ckb": ("ckb", ARABIC), "diq": ("zza", LATIN)}
DISPLAY_LANGS = ("tr", "en", "ar", "fa")
MATCH_LANGS = ("en", "tr", "de", "fr", "ar", "fa")
ALL_LANGS = tuple(dict.fromkeys((*KURDISH, *DISPLAY_LANGS, *MATCH_LANGS)))

# Words that differ between naming conventions but not between places.
_NOISE = {
    "district",
    "county",
    "province",
    "governorate",
    "merkez",
    "ilcesi",
    "ilce",
    "ili",
    "shahrestan",
    "ostan",
    "qada",
    "qadaa",
    "kaza",
    "nahiya",
    "mintaqat",
    "muhafazat",
    "kreis",
    "provinz",
    "distrikt",
    "gouvernorat",
    "district de",
    "of",
    "شهرستان",
    "استان",
    "قضاء",
    "محافظة",
    "منطقة",
}
_ARTICLE = re.compile(r"^(al|el|ar|as|ad|an|at|ash|az|ad|ul)[\s-]+")
_ARABIC_ARTICLE = re.compile(r"^ال")


def query(country: str, level: int) -> str:
    prov_cls, dist_cls = CLASSES[country]
    langs = ", ".join(f'"{x}"' for x in ALL_LANGS)
    labels = (
        '{ ?item rdfs:label ?label . BIND("l" AS ?kind) } UNION '
        '{ ?item skos:altLabel ?label . BIND("a" AS ?kind) } '
        f"BIND(LANG(?label) AS ?lang) FILTER(?lang IN ({langs}))"
    )
    if level == 1:
        return (
            "SELECT ?item ?iso ?kind ?lang ?label WHERE { "
            f"?item wdt:P31 wd:{prov_cls} ; wdt:P300 ?iso . "
            "FILTER NOT EXISTS { ?item wdt:P576 [] } "
            f"{labels} }}"
        )
    return (
        "SELECT ?item ?parent ?kind ?lang ?label WHERE { "
        f"?item wdt:P31 wd:{dist_cls} ; wdt:P131 ?parent . ?parent wdt:P31 wd:{prov_cls} . "
        "FILTER NOT EXISTS { ?item wdt:P576 [] } "
        f"{labels} }}"
    )


@dataclass
class WdUnit:
    qid: str
    iso: str = ""
    parents: set[str] = field(default_factory=set)
    labels: dict[str, str] = field(default_factory=dict)
    aliases: dict[str, list[str]] = field(default_factory=dict)

    def match_keys(self) -> set[str]:
        out = {norm(v) for k, v in self.labels.items() if k in MATCH_LANGS}
        out |= {norm(a) for k, vs in self.aliases.items() if k in MATCH_LANGS for a in vs}
        out.discard("")
        return out


def parse(data: dict[str, Any]) -> dict[str, WdUnit]:
    units: dict[str, WdUnit] = {}
    for b in data.get("results", {}).get("bindings", []):
        qid = b["item"]["value"].rsplit("/", 1)[-1]
        u = units.setdefault(qid, WdUnit(qid))
        if "iso" in b:
            u.iso = b["iso"]["value"]
        if "parent" in b:
            u.parents.add(b["parent"]["value"].rsplit("/", 1)[-1])
        lang, label = b["lang"]["value"], b["label"]["value"].strip()
        if b["kind"]["value"] == "l":
            u.labels[lang] = label
        else:
            u.aliases.setdefault(lang, []).append(label)
    return units


def norm(name: str) -> str:
    """Comparable key: folded, without articles, admin words and brackets."""
    s = fold(re.sub(r"\(.*?\)", " ", name or ""))
    s = _ARABIC_ARTICLE.sub("", _ARTICLE.sub("", s))
    words = [w for w in re.split(r"[\s\-_'’.,]+", s) if w and w not in _NOISE]
    words = [_ARTICLE.sub("", w) if len(w) > 3 else w for w in words]
    return "".join(words)


def iso_key(code: str) -> str:
    """Normalise ISO 3166-2 codes (our Syrian codes use 'SYR-')."""
    code = code.upper().strip()
    return "SY-" + code[4:] if code.startswith("SYR-") else code


@dataclass(frozen=True)
class Match:
    unit: WdUnit
    exact: bool


def match_district(names: list[str], candidates: list[WdUnit]) -> Match | None:
    """Exact key match if unique; otherwise one clearly best fuzzy match."""
    ours = {norm(n) for n in names if n}
    ours.discard("")
    if not ours:
        return None
    exact = [c for c in candidates if ours & c.match_keys()]
    if len(exact) == 1:
        return Match(exact[0], True)
    if exact:
        return None
    scored = sorted(
        (
            (
                max(
                    difflib.SequenceMatcher(None, o, k).ratio() for o in ours for k in c.match_keys() or {""}
                ),
                i,
            )
            for i, c in enumerate(candidates)
        ),
        reverse=True,
    )
    if scored and scored[0][0] >= 0.85 and (len(scored) == 1 or scored[0][0] - scored[1][0] >= 0.1):
        return Match(candidates[scored[0][1]], False)
    return None


@dataclass(frozen=True)
class KurdishName:
    variety: str
    script: str
    name: str
    auto_accept: bool


def kurdish_names(unit: WdUnit, exact: bool) -> list[KurdishName]:
    out = []
    for lang, (variety, expected) in KURDISH.items():
        value = clean(unit.labels.get(lang, ""))
        if not value:
            continue
        script = detect_script(value)
        out.append(
            KurdishName(
                variety=variety,
                script=script if script in (LATIN, ARABIC) else expected,
                name=value,
                auto_accept=exact and script == expected,
            )
        )
    return out


# Admin words around a label ("Kuluncak District", "محافظة أربيل"). Only these
# fixed words are removed; the name itself is never altered.
_SUFFIX = re.compile(
    r"\s*(\((district|county|province|ilçe|il|merkez)\)|\b(district|county|province|governorate|ilçesi|ili|eyaleti|"
    r"vilayeti|valiliği|muhafazası|kazası|şehristanı)|(ilçesi|ili))\s*$",
    re.I,
)
_PREFIX = re.compile(
    r"^\s*(محافظة|قضاء|منطقة|ناحية|ولاية|مديرية|شهرستان|استان|بخش|پارێزگای|قەزای)\s+",
    re.I,
)


# Kurmanji puts the name after an ezafe ("Parêzgeha Hewlêr"); the name may then
# be inflected ("Parêzgeha Mêrdînê"), so the prefix is only dropped when the
# remainder does not end like an oblique form.
_KMR_PREFIX = re.compile(r"^\s*(parêzgeha|navçeya|qezaya|herêma|wılayetê|wilayetê)\s+(.+)$", re.I)
# Disambiguation in brackets ("Rıha (wılayet)", "Duhok (bajar)").
_BRACKET = re.compile(r"\s*\([^)]*\)\s*$")


def clean(label: str) -> str:
    out = _PREFIX.sub("", _SUFFIX.sub("", _BRACKET.sub("", label.strip()))).strip()
    m = _KMR_PREFIX.match(out)
    # Oblique endings: Kurmanji -ê/-î/-yê/-ya, Zazaki (after "wılayetê") also -i/-ı/-e.
    zazaki = m is not None and m.group(1).lower() in ("wılayetê", "wilayetê")
    oblique = r"(ê|î|yê|ya|i|ı|e)$" if zazaki else r"(ê|î|yê|ya)$"
    if m and not re.search(oblique, m.group(2)):
        out = m.group(2)
    return out or label.strip()


def display_names(unit: WdUnit) -> dict[str, str]:
    out = {}
    for lang in DISPLAY_LANGS:
        value = clean(unit.labels.get(lang, ""))
        if not value:
            continue
        want_arabic = lang in ("ar", "fa")
        if (detect_script(value) == ARABIC) == want_arabic:
            out[lang] = value
    return out
