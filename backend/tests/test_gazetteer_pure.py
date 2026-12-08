"""Tests for source handling and OSM name rules (no database)."""

import hashlib
import json

import pytest

from nexse.gazetteer import osm
from nexse.gazetteer.sources import (
    LevelSource,
    SourceError,
    check_count,
    fetch,
    load_config,
    merge_features,
    parse_geojson,
)

SQ = {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]]}


def feat(name, iso="", sid="x"):
    return {
        "type": "Feature",
        "properties": {"shapeName": name, "shapeISO": iso, "shapeID": sid},
        "geometry": SQ,
    }


def test_merge_only_features_with_same_code():
    out = merge_features(
        [
            feat("Mazandaran", "IR-21", "a"),
            feat("Mazandaran", "IR-21", "b"),
            feat("Kale", "", "c"),
            feat("Kale", "", "d"),
        ]
    )
    assert [(m.name, m.refs) for m in out] == [("Mazandaran", ["a", "b"]), ("Kale", ["c"]), ("Kale", ["d"])]


def test_merge_rejects_unnamed_features():
    with pytest.raises(SourceError):
        merge_features([feat("")])


def _src(expected, tol=0):
    return LevelSource("TR", "TUR", 1, "geoboundaries", "u", "u", "l", "", "", expected, tol)


def test_check_count():
    check_count(_src(81), 81, 81)
    check_count(_src(431, 1), 432, 432)
    with pytest.raises(SourceError, match="expected 973"):
        check_count(_src(973), 999, 999)


def test_parse_geojson():
    body = json.dumps({"type": "FeatureCollection", "features": [feat("A")]}).encode()
    assert len(parse_geojson(body)) == 1
    with pytest.raises(SourceError):
        parse_geojson(b'{"type": "Feature"}')


def test_fetch_uses_cache_and_offline(tmp_path):
    url = "https://example.invalid/file.geojson"
    with pytest.raises(SourceError):
        fetch(url, tmp_path, offline=True)
    from nexse.gazetteer.sources import cache_path

    cache_path(tmp_path, url).write_bytes(b"cached")
    body, sha = fetch(url, tmp_path, offline=True)
    assert body == b"cached" and sha == hashlib.sha256(b"cached").hexdigest()


def test_repository_config_loads_and_pins_snapshot():
    from django.conf import settings

    cfg = load_config(settings.NEXSE["GAZETTEER_SOURCES_FILE"])
    assert set(cfg) == {"TR", "IQ", "IR", "SY"}
    for c in cfg.values():
        assert set(c.levels) == {1, 2}
        for lvl in c.levels.values():
            assert "/snapshots/" in lvl.url and lvl.license and lvl.expected_units > 0


# --- OSM name rules ----------------------------------------------------------


def unit(tags):
    return osm.OsmUnit(1, 4, 37.9, 40.2, tags)


def test_overpass_query():
    q = osm.overpass_query("TR", [6, 4, 4])
    assert '"ISO3166-1"="TR"' in q and "^(4|6)$" in q


def test_parse_overpass_skips_bad_elements():
    data = {
        "elements": [
            {"type": "relation", "id": 1, "center": {"lat": 1, "lon": 2}, "tags": {"admin_level": "4"}},
            {"type": "relation", "id": 2, "tags": {"admin_level": "4"}},
            {"type": "way", "id": 3, "center": {"lat": 1, "lon": 2}, "tags": {"admin_level": "4"}},
            {"type": "relation", "id": 4, "center": {"lat": 1, "lon": 2}, "tags": {"admin_level": "x"}},
        ]
    }
    out = osm.parse_overpass(data)
    assert [u.osm_id for u in out] == [1]
    assert out[0].ref == "osm:relation/1"


def test_same_unit_uses_folded_latin_names():
    assert osm.same_unit(unit({"name:tr": "Diyarbakır", "name:ku": "Amed"}), ["Diyarbakir"])
    assert not osm.same_unit(unit({"name:en": "Batman"}), ["Siirt"])
    assert not osm.same_unit(unit({"name:en": "X"}), [""])


def test_kurdish_names_only_from_existing_tags():
    u = unit({"name:ku": "Amed", "name:ckb": "ئامەد", "name:diq": "Diyarbekir", "name:en": "Diyarbakır"})
    names = {(c.variety, c.script, c.name, c.auto_accept) for c in osm.kurdish_names(u, matched=True)}
    assert names == {
        ("kmr", "latn", "Amed", True),
        ("ckb", "arab", "ئامەد", True),
        ("zza", "latn", "Diyarbekir", True),
    }
    assert all(not c.auto_accept for c in osm.kurdish_names(u, matched=False))
    assert osm.kurdish_names(unit({"name:en": "X"}), True) == []


def test_unexpected_script_is_never_auto_accepted():
    (c,) = osm.kurdish_names(unit({"name:ku": "ئامەد"}), matched=True)
    assert c.script == "arab" and not c.auto_accept
    (c,) = osm.kurdish_names(unit({"name:ckb": "123"}), matched=True)
    assert c.script == "arab" and not c.auto_accept


def test_local_official_name():
    assert osm.local_official_name(unit({"name": "Diyarbakır"}), "TR") is None
    assert osm.local_official_name(unit({"name:ar": "أربيل"}), "IQ") == "أربيل"
    assert osm.local_official_name(unit({"name:fa": "کرمانشاه"}), "IR") == "کرمانشاه"
    assert osm.local_official_name(unit({"name": "Erbil"}), "IQ") is None
