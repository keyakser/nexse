"""Gazetteer import, stable ids, supersession and search (needs PostGIS)."""

import json

import pytest
from django.db import IntegrityError
from django.test import Client

from nexse.core.models import Variety
from nexse.gazetteer.importer import import_country
from nexse.gazetteer.models import (
    Country,
    District,
    GazetteerSource,
    GazetteerVersion,
    NameSource,
    NameStatus,
    PlaceName,
    Province,
)
from nexse.gazetteer.sources import LevelSource, cache_path

pytestmark = pytest.mark.django_db


def box(x0, y0, x1, y1):
    return {"type": "Polygon", "coordinates": [[[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]]}


def fc(*features):
    return json.dumps({"type": "FeatureCollection", "features": list(features)}).encode()


def f(name, geom, iso="", sid=None):
    return {
        "type": "Feature",
        "geometry": geom,
        "properties": {"shapeName": name, "shapeISO": iso, "shapeID": sid or name},
    }


def write_level(tmp_path, tag, body, expected):
    url = f"https://example.invalid/{tag}.geojson"
    cache_path(tmp_path, url).write_bytes(body)
    return LevelSource("TR", "TUR", 0, "geoboundaries", url, url, "ODbL-1.0", "", "", expected)


def run_import(tmp_path, version, l1, l2, n1, n2):
    levels = {
        1: write_level(tmp_path, f"{version}-1", l1, n1),
        2: write_level(tmp_path, f"{version}-2", l2, n2),
    }
    v = GazetteerVersion.objects.create(version=version)
    return import_country(Country.objects.get(code="TR"), levels, v, tmp_path, offline=True)


PROVINCES = fc(f("Diyarbakır", box(0, 0, 2, 2), "TR-21"), f("Şırnak", box(2, 0, 4, 2), "TR-73"))
DISTRICTS = fc(
    f("Bismil", box(0, 0, 1, 2)),
    f("Sur", box(1, 0, 2, 1)),
    f("Sur", box(1, 1, 2, 2), sid="Sur-2"),  # same unit split in two features
    f("Cizre", box(2, 0, 4, 2)),
)


def test_import_creates_units_with_parents_and_sources(tmp_path):
    reports = run_import(tmp_path, "v1", PROVINCES, DISTRICTS, 2, 3)
    assert [(r.level, r.created) for r in reports] == [(1, 2), (2, 3)]
    assert set(Province.objects.values_list("id", flat=True)) == {"tr.diyarbakir", "tr.sirnak"}
    cizre = District.objects.get(official_name_latin="Cizre")
    assert cizre.province_id == "tr.sirnak"
    assert cizre.id == "tr.sirnak.cizre"
    sur = District.objects.get(official_name_latin="Sur")
    assert sur.geom.area == pytest.approx(2.0)  # both features merged
    assert sur.geom.valid and sur.geom_web.valid
    assert sur.geom.contains(sur.centroid)
    assert GazetteerSource.objects.count() == 2


def test_reimport_keeps_ids_and_supersedes_removed_units(tmp_path):
    run_import(tmp_path, "v1", PROVINCES, DISTRICTS, 2, 3)
    # v2: Bismil renamed by source, Sur split into Sur + Yenişehir.
    districts_v2 = fc(
        f("Bismil (new spelling)", box(0, 0, 1, 2)),
        f("Yenişehir", box(1, 1, 2, 2)),
        f("Cizre", box(2, 0, 4, 2)),
    )
    run_import(tmp_path, "v2", PROVINCES, districts_v2, 2, 3)
    bismil = District.objects.get(id="tr.diyarbakir.bismil")
    assert bismil.official_name_latin == "Bismil (new spelling)"  # matched spatially
    assert not bismil.is_superseded
    sur = District.objects.get(id="tr.diyarbakir.sur")
    assert sur.is_superseded and sur.superseded_by_id == "tr.diyarbakir.yenisehir"
    assert District.objects.filter(superseded_in__isnull=True).count() == 3


def test_count_mismatch_aborts(tmp_path):
    from nexse.gazetteer.sources import SourceError

    with pytest.raises(SourceError):
        run_import(tmp_path, "v1", PROVINCES, DISTRICTS, 81, 3)
    assert not Province.objects.exists()


def test_search_is_accent_and_script_insensitive(tmp_path):
    run_import(tmp_path, "v1", PROVINCES, DISTRICTS, 2, 3)
    p = Province.objects.get(id="tr.diyarbakir")
    PlaceName.objects.create(
        province=p,
        variety=Variety.objects.get(code="kmr"),
        script="latn",
        name="Amed",
        source=NameSource.TEAM,
        status=NameStatus.ACCEPTED,
    )
    PlaceName.objects.create(
        province=p,
        variety=Variety.objects.get(code="ckb"),
        script="arab",
        name="ئامەد",
        source=NameSource.TEAM,
        status=NameStatus.ACCEPTED,
    )
    p.refresh_search_text()
    p.save()
    c = Client()

    def ids(q):
        r = c.get("/api/v1/gazetteer/countries/tr/provinces", {"q": q})
        assert r.status_code == 200
        return [x["id"] for x in r.json()["results"]]

    assert ids("Sirnak") == ["tr.sirnak"]
    assert ids("diyarbakir") == ["tr.diyarbakir"]
    assert ids("amed") == ["tr.diyarbakir"]
    assert ids("ئامه") == ["tr.diyarbakir"]  # ە folded to ه
    r = c.get("/api/v1/gazetteer/provinces/tr.diyarbakir/districts", {"q": "bism"})
    assert [x["id"] for x in r.json()["results"]] == ["tr.diyarbakir.bismil"]


def test_pending_names_are_not_public(tmp_path):
    run_import(tmp_path, "v1", PROVINCES, DISTRICTS, 2, 3)
    p = Province.objects.get(id="tr.sirnak")
    PlaceName.objects.create(
        province=p,
        variety=Variety.objects.get(code="kmr"),
        script="latn",
        name="Pending",
        source=NameSource.OSM,
        status=NameStatus.PENDING,
    )
    r = Client().get("/api/v1/gazetteer/countries/TR/provinces")
    sirnak = next(x for x in r.json()["results"] if x["id"] == "tr.sirnak")
    assert sirnak["kurdish_names"] == []


def test_placename_needs_exactly_one_unit():
    with pytest.raises(IntegrityError):
        PlaceName.objects.create(
            variety=Variety.objects.get(code="kmr"), script="latn", name="X", source=NameSource.TEAM
        )


def test_seeded_countries_and_varieties():
    assert set(Country.objects.values_list("code", flat=True)) >= {"TR", "IQ", "IR", "SY"}
    assert Country.objects.get(code="TR").level1_terms["tr"] == "İl"
    assert list(Variety.objects.filter(is_active=True).values_list("code", flat=True)) == ["kmr"]
    assert Variety.objects.get(code="ckb").direction == "rtl"
    r = Client().get("/api/v1/gazetteer/countries")
    assert r.status_code == 200 and len(r.json()["results"]) == 4


def test_focus_regions_with_aliases(tmp_path):
    from nexse.gazetteer.focus import sync_focus_regions

    run_import(tmp_path, "v1", PROVINCES, DISTRICTS, 2, 3)
    cfg = tmp_path / "focus.yaml"
    cfg.write_text(
        "countries:\n"
        "  TR:\n"
        "    provinces:\n"
        "      - Diyarbakir\n"  # no accents: still matches Diyarbakır
        "      - Nowhere\n"
        "    districts:\n"
        "      - province: {name: Sirnak, source_names: [Şırnak]}\n"
        "        districts:\n"
        "          - {name: Cizira, source_names: [Cizre]}\n"
        "          - Missing\n"
        "      - province: Atlantis\n"
        "        districts: [X]\n",
        encoding="utf-8",
    )
    unmatched = sync_focus_regions(cfg)
    assert unmatched == ["TR province Nowhere", "TR district Sirnak/Missing", "TR province Atlantis"]
    assert set(Province.objects.filter(is_focus=True).values_list("id", flat=True)) == {
        "tr.diyarbakir",
        "tr.sirnak",
    }
    focus_d = set(District.objects.filter(is_focus=True).values_list("id", flat=True))
    assert focus_d == {"tr.diyarbakir.bismil", "tr.diyarbakir.sur", "tr.sirnak.cizre"}


def test_repository_focus_file_is_valid_yaml():
    import yaml
    from django.conf import settings

    from nexse.gazetteer.focus import sync_focus_regions

    data = yaml.safe_load(open(settings.NEXSE["FOCUS_REGIONS_FILE"], encoding="utf-8"))
    assert set(data["countries"]) == {"TR", "IQ", "IR", "SY"}
    # With an empty gazetteer every entry is reported, nothing crashes.
    assert len(sync_focus_regions(settings.NEXSE["FOCUS_REGIONS_FILE"])) > 0
