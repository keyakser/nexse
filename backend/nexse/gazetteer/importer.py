"""Import provinces and districts into PostGIS, keeping ids stable.

Matching an incoming unit to an existing one, in order:

1. same country/level and same non-empty source code (e.g. ISO 3166-2);
2. same parent and same folded name;
3. strong spatial overlap (intersection covers > 50% of both areas).

Matched units keep their id and get the new geometry. New units get a new
id. Existing units that no longer appear are marked superseded (never
deleted) and point to the new unit that overlaps them most.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from django.contrib.gis.geos import GEOSGeometry, MultiPolygon, Polygon
from django.db import transaction

from nexse.gazetteer.models import (
    AdminUnit,
    Country,
    District,
    GazetteerSource,
    GazetteerVersion,
    Province,
)
from nexse.gazetteer.sources import (
    LevelSource,
    MergedFeature,
    check_count,
    fetch,
    merge_features,
    parse_geojson,
)
from nexse.lib.textfold import fold, fold_key, slugify_ascii

log = logging.getLogger(__name__)

OVERLAP_MATCH = 0.5

Unit = Province | District


def valid_multipolygon(polys: Sequence[Polygon]) -> MultiPolygon:
    """MultiPolygon from parts; repaired (e.g. adjacent parts dissolved) if invalid."""
    mp = MultiPolygon(list(polys), srid=4326)
    if not mp.valid:
        mp = MultiPolygon(_polygons(mp.make_valid()), srid=4326)
    return mp


def to_multipolygon(geoms: Sequence[dict[str, Any]]) -> MultiPolygon:
    polys: list[Polygon] = []
    for g in geoms:
        polys.extend(_polygons(GEOSGeometry(json.dumps(g), srid=4326)))
    return valid_multipolygon(polys)


def _polygons(g: GEOSGeometry) -> list[Polygon]:
    if isinstance(g, Polygon):
        return [g]
    out: list[Polygon] = []
    if g.geom_type in ("MultiPolygon", "GeometryCollection"):
        for part in g:
            out.extend(_polygons(part))
    return out


def overlap_ratio(a: GEOSGeometry, b: GEOSGeometry) -> float:
    """Intersection area relative to the *larger* of the two areas."""
    if not a.intersects(b):
        return 0.0
    inter = a.intersection(b).area
    biggest = max(a.area, b.area)
    return inter / biggest if biggest else 0.0


@dataclass
class Incoming:
    name: str
    code: str
    refs: list[str]
    geom: MultiPolygon
    geom_web: MultiPolygon
    parent: Province | None = None


@dataclass
class LevelReport:
    country: str
    level: int
    raw_features: int
    units: int
    created: int = 0
    updated: int = 0
    superseded: int = 0


WEB_SIMPLIFY_TOLERANCE = 0.002  # degrees, fallback only


def load_level(src: LevelSource, cache_dir: Path, offline: bool) -> tuple[list[Incoming], dict[str, Any]]:
    full_body, full_sha = fetch(src.url, cache_dir, offline)
    simp_body, simp_sha = fetch(src.simplified_url, cache_dir, offline)
    full_raw = parse_geojson(full_body)
    full = merge_features(full_raw)
    simp_list = merge_features(parse_geojson(simp_body))
    by_ref = {r: m for m in simp_list for r in m.refs if r}
    out: list[Incoming] = []
    for m in full:
        s: MergedFeature | None = next((by_ref[r] for r in m.refs if r in by_ref), None)
        geom = to_multipolygon(m.geometries)
        if s is not None:
            web = to_multipolygon(s.geometries)
        else:
            # No simplified twin (ids differ): simplify per unit as fallback.
            simplified = geom.simplify(WEB_SIMPLIFY_TOLERANCE, preserve_topology=True)
            web = valid_multipolygon(_polygons(simplified))
        out.append(Incoming(name=m.name, code=m.code, refs=m.refs, geom=geom, geom_web=web))
    meta = {
        "raw_features": len(full_raw),
        "sha256": full_sha,
        "simplified_sha256": simp_sha,
    }
    return out, meta


def merge_same_parent(items: list[Incoming]) -> list[Incoming]:
    """Merge code-less features with the same name in the same province.

    Same-name features in different provinces stay separate units (e.g. the
    23 repeated district names in Turkey, or the mislabelled second "Paveh"
    in the IRN file, which lies in Tehran province).
    """
    merged: dict[tuple[str, str, str], Incoming] = {}
    out: list[Incoming] = []
    for it in items:
        key = (fold(it.name), it.code, it.parent.id if it.parent else "")
        prev = merged.get(key)
        if prev is None:
            merged[key] = it
            out.append(it)
            continue
        prev.refs += it.refs
        prev.geom = valid_multipolygon(_polygons(prev.geom) + _polygons(it.geom))
        prev.geom_web = valid_multipolygon(_polygons(prev.geom_web) + _polygons(it.geom_web))
    return out


def assign_parents(items: list[Incoming], country: Country) -> None:
    """ADM2 files carry no parent: find the province spatially."""
    provinces = list(Province.objects.filter(country=country, superseded_in__isnull=True))
    for it in items:
        pt = it.geom.point_on_surface
        parent = next((p for p in provinces if p.geom.contains(pt)), None)
        if parent is None:
            scored = [(overlap_ratio(p.geom, it.geom), p) for p in provinces]
            scored.sort(key=lambda x: x[0], reverse=True)
            if not scored or scored[0][0] == 0:
                raise RuntimeError(f"no province found for district {it.name}")
            parent = scored[0][1]
        it.parent = parent


def _new_id(prefix: str, name: str, refs: list[str], taken: set[str]) -> str:
    slug = slugify_ascii(name) or fold_key(refs[0] if refs else "unit")[:16] or "unit"
    base = f"{prefix}.{slug}"
    candidate, n = base, 2
    while candidate in taken:
        candidate, n = f"{base}-{n}", n + 1
    taken.add(candidate)
    return candidate


def _find_match(it: Incoming, existing: list[Unit], used: set[str]) -> Unit | None:
    free = [e for e in existing if e.id not in used]
    if it.code:
        for e in free:
            if e.source_code == it.code:
                return e
    name = fold(it.name)
    same_name = [
        e
        for e in free
        if fold(e.official_name_latin) == name
        and (it.parent is None or getattr(e, "province_id", None) == it.parent.id)
    ]
    if len(same_name) == 1:
        return same_name[0]
    best: Unit | None = None
    best_ratio = OVERLAP_MATCH
    for e in free:
        r = overlap_ratio(e.geom, it.geom)
        if r > best_ratio:
            best, best_ratio = e, r
    return best


def import_level(
    items: list[Incoming],
    country: Country,
    level: int,
    version: GazetteerVersion,
    report: LevelReport,
) -> list[Unit]:
    model: type[AdminUnit] = Province if level == 1 else District
    existing: list[Unit] = list(model.objects.filter(country=country, superseded_in__isnull=True))  # type: ignore[attr-defined]
    taken = set(model.objects.values_list("id", flat=True))  # type: ignore[attr-defined]
    used: set[str] = set()
    current: list[Unit] = []
    for it in items:
        unit = _find_match(it, existing, used)
        if unit is None:
            prefix = country.code.lower() if level == 1 else it.parent.id  # type: ignore[union-attr]
            unit = model(  # type: ignore[assignment]
                id=_new_id(prefix, it.name, it.refs, taken),
                country=country,
                introduced_in=version,
            )
            report.created += 1
        else:
            report.updated += 1
        used.add(unit.id)
        unit.official_name_latin = it.name
        if country.code == "TR" and not unit.official_name:
            unit.official_name = it.name  # Turkish official script is Latin
        unit.source_code = it.code
        unit.source_ref = ",".join(r for r in it.refs if r)[:64]
        unit.geom = it.geom
        unit.geom_web = it.geom_web
        unit.centroid = it.geom.point_on_surface
        if level == 2:
            unit.province = it.parent  # type: ignore[union-attr]
        unit.save()
        unit.refresh_search_text()
        unit.save(update_fields=["search_text"])
        current.append(unit)

    for old in existing:
        if old.id in used:
            continue
        scored = sorted(current, key=lambda u: overlap_ratio(old.geom, u.geom), reverse=True)
        old.superseded_in = version
        old.superseded_by = scored[0] if scored and overlap_ratio(old.geom, scored[0].geom) > 0 else None  # type: ignore[assignment]
        old.save(update_fields=["superseded_in", "superseded_by"])
        report.superseded += 1
    return current


@transaction.atomic
def import_country(
    country: Country,
    levels: dict[int, LevelSource],
    version: GazetteerVersion,
    cache_dir: Path,
    offline: bool = False,
) -> list[LevelReport]:
    reports: list[LevelReport] = []
    for level in (1, 2):
        src = levels[level]
        items, meta = load_level(src, cache_dir, offline)
        if level == 2:
            assign_parents(items, country)
        items = merge_same_parent(items)
        check_count(src, meta["raw_features"], len(items))
        report = LevelReport(country.code, level, meta["raw_features"], len(items))
        import_level(items, country, level, version, report)
        GazetteerSource.objects.create(
            gazetteer_version=version,
            name=f"{src.kind} {src.iso3} level {level}",
            kind=src.kind,
            country_code=country.code,
            level=level,
            url=src.url,
            license=src.license,
            license_url=src.license_url,
            attribution=src.attribution,
            checksum_sha256=meta["sha256"],
            unit_count=len(items),
            metadata={**meta, "simplified_url": src.simplified_url, "notes": src.notes},
        )
        reports.append(report)
        log.info("imported %s", report)
    return reports
