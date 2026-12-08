"""Kurdish place names from OpenStreetMap tags (no Django imports).

Only *existing* tags are used: ``name:ku``/``name:kmr`` (Kurmanji),
``name:ckb`` (Sorani), ``name:diq``/``name:zza`` (Zazaki). Nothing is
translated or transliterated. A name is auto-accepted only when the OSM
element clearly is the same unit (its Latin name folds to the same string as
ours); otherwise it goes to the moderator review queue.

OSM data is © OpenStreetMap contributors, ODbL 1.0. Names derived from it
must be attributed, and the derived gazetteer shared alike
(see docs/geography.md).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from nexse.lib.scripts import ARABIC, LATIN, detect_script
from nexse.lib.textfold import fold_key

OVERPASS_URL = "https://overpass-api.de/api/interpreter"  # hosted in Germany

# OSM tag -> (variety code, expected script)
KURDISH_TAGS: dict[str, tuple[str, str]] = {
    "name:ku": ("kmr", LATIN),
    "name:kmr": ("kmr", LATIN),
    "name:ckb": ("ckb", ARABIC),
    "name:diq": ("zza", LATIN),
    "name:zza": ("zza", LATIN),
}
LATIN_NAME_TAGS = ("name:en", "int_name", "name:tr", "name:latin", "name")


def overpass_query(iso2: str, admin_levels: Iterable[int]) -> str:
    levels = "|".join(str(x) for x in sorted(set(admin_levels)))
    return (
        "[out:json][timeout:900];"
        f'area["ISO3166-1"="{iso2}"]["admin_level"="2"]->.c;'
        f'rel(area.c)["boundary"="administrative"]["admin_level"~"^({levels})$"];'
        "out tags center;"
    )


@dataclass(frozen=True)
class OsmUnit:
    osm_id: int
    admin_level: int
    lat: float
    lon: float
    tags: dict[str, str]

    @property
    def ref(self) -> str:
        return f"osm:relation/{self.osm_id}"


def parse_overpass(data: dict[str, Any]) -> list[OsmUnit]:
    out = []
    for el in data.get("elements", []):
        c = el.get("center")
        tags = el.get("tags") or {}
        if el.get("type") != "relation" or not c or "admin_level" not in tags:
            continue
        try:
            level = int(tags["admin_level"])
        except ValueError:
            continue
        out.append(OsmUnit(el["id"], level, float(c["lat"]), float(c["lon"]), tags))
    return out


def same_unit(osm: OsmUnit, official_names: Iterable[str]) -> bool:
    """True if one of the OSM Latin names folds to one of our names."""
    ours = {fold_key(n) for n in official_names if n}
    ours.discard("")
    return any(fold_key(osm.tags.get(t, "")) in ours for t in LATIN_NAME_TAGS)


@dataclass(frozen=True)
class NameCandidate:
    variety: str
    script: str
    name: str
    auto_accept: bool


def kurdish_names(osm: OsmUnit, matched: bool) -> list[NameCandidate]:
    """Kurdish names from the tags. Unexpected scripts are never auto-accepted."""
    out = []
    for tag, (variety, expected) in KURDISH_TAGS.items():
        value = (osm.tags.get(tag) or "").strip()
        if not value:
            continue
        script = detect_script(value)
        ok_script = script == expected
        out.append(
            NameCandidate(
                variety=variety,
                script=script if script in (LATIN, ARABIC) else expected,
                name=value,
                auto_accept=matched and ok_script,
            )
        )
    return out


def local_official_name(osm: OsmUnit, country: str) -> str | None:
    """Official-script name for IQ/SY (Arabic) and IR (Persian) from ``name``."""
    if country not in {"IQ", "SY", "IR"}:
        return None
    value = (osm.tags.get("name:ar" if country != "IR" else "name:fa") or osm.tags.get("name") or "").strip()
    return value if value and detect_script(value) == ARABIC else None
