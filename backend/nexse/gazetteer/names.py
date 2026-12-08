"""Place names per UI language.

``display_names`` (Wikidata labels: tr/en/ar/fa) plus *accepted* Kurdish names
(PlaceName) for kmr/ckb/zza. Languages without a name are left out, so the
client falls back to the official name.
"""

from __future__ import annotations

from typing import Any

# UI language -> (variety, preferred script)
KURDISH_UI: dict[str, tuple[str, str]] = {
    "kmr": ("kmr", "latn"),
    "ckb": ("ckb", "arab"),
    "zza": ("zza", "latn"),
}


# Which accepted name to show when a unit has several for one variety.
SOURCE_PRIORITY = {"moderator": 0, "team": 1, "wiktionary": 2, "osm": 3, "wikidata": 4}


def localized(display_names: dict[str, str] | None, kurdish: list[dict[str, str]]) -> dict[str, str]:
    out = dict(display_names or {})
    kurdish = sorted(kurdish, key=lambda n: SOURCE_PRIORITY.get(n.get("source", ""), 9))
    for lang, (variety, script) in KURDISH_UI.items():
        same = [n["name"] for n in kurdish if n["variety"] == variety]
        best = [n["name"] for n in kurdish if n["variety"] == variety and n["script"] == script]
        if best or same:
            out[lang] = (best or same)[0]
    return out


def unit_names(unit: Any) -> dict[str, str]:
    """Convenience for single units (one query for the accepted names)."""
    from nexse.gazetteer.models import NameStatus  # noqa: PLC0415 - avoid import cycle

    kurdish = [
        {"variety": n.variety.code, "script": n.script, "name": n.name, "source": n.source}
        for n in unit.names.filter(status=NameStatus.ACCEPTED).select_related("variety")
    ]
    return localized(unit.display_names, kurdish)
