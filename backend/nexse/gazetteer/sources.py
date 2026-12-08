"""Fetching and checking boundary source files (no Django imports).

Everything that touches the network goes through :func:`fetch`, which caches
files on disk by URL so an import can be repeated offline and byte-for-byte.
"""

from __future__ import annotations

import hashlib
import json
import urllib.parse
import urllib.request
from collections import OrderedDict
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

USER_AGENT = "nexse-gazetteer-import (+https://github.com/keyakser/nexse)"


class SourceError(RuntimeError):
    pass


@dataclass
class LevelSource:
    country: str
    iso3: str
    level: int
    kind: str
    url: str
    simplified_url: str
    license: str
    license_url: str
    attribution: str
    expected_units: int
    tolerance: int = 0
    metadata_url: str = ""
    notes: str = ""


@dataclass
class CountrySource:
    code: str
    iso3: str
    levels: dict[int, LevelSource] = field(default_factory=dict)
    osm_admin_levels: dict[int, list[int]] = field(default_factory=dict)


def load_config(path: str | Path) -> dict[str, CountrySource]:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    out: dict[str, CountrySource] = {}
    for code, c in raw["countries"].items():
        cs = CountrySource(code=code, iso3=c["iso3"])
        for lvl, s in c["levels"].items():
            lvl = int(lvl)
            cs.levels[lvl] = LevelSource(
                country=code,
                iso3=c["iso3"],
                level=lvl,
                kind=s.get("kind", "geoboundaries"),
                url=s["url"],
                simplified_url=s.get("simplified_url", s["url"]),
                license=s["license"],
                license_url=s.get("license_url", ""),
                attribution=s.get("attribution", ""),
                expected_units=int(s["expected_units"]),
                tolerance=int(s.get("tolerance", 0)),
                metadata_url=s.get("metadata_url", ""),
                notes=s.get("notes", ""),
            )
        cs.osm_admin_levels = {
            int(k): [int(x) for x in v] for k, v in (c.get("osm_admin_levels") or {}).items()
        }
        out[code] = cs
    return out


def cache_path(cache_dir: Path, url: str) -> Path:
    digest = hashlib.sha256(url.encode()).hexdigest()[:16]
    name = Path(urllib.parse.urlparse(url).path).name or "download"
    return cache_dir / f"{digest}-{name}"


def fetch(
    url: str,
    cache_dir: Path,
    offline: bool = False,
    data: bytes | None = None,
    cache_key: str | None = None,
) -> tuple[bytes, str]:
    """Return (bytes, sha256) for ``url``, using the on-disk cache."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_path(cache_dir, cache_key or url)
    if path.exists():
        body = path.read_bytes()
    elif offline:
        raise SourceError(f"offline and not cached: {url}")
    else:
        req = urllib.request.Request(url, data=data, headers={"User-Agent": USER_AGENT})  # noqa: S310
        try:
            with urllib.request.urlopen(req, timeout=900) as resp:  # noqa: S310 - fixed https URLs
                body = resp.read()
        except OSError as e:  # URLError and HTTPError are OSErrors
            raise SourceError(f"download failed for {url}: {e}") from e
        path.write_bytes(body)
    return body, hashlib.sha256(body).hexdigest()


@dataclass
class MergedFeature:
    """One administrative unit; duplicates in the source are merged."""

    name: str
    code: str
    refs: list[str]
    geometries: list[dict[str, Any]]


def merge_features(features: Iterable[dict[str, Any]]) -> list[MergedFeature]:
    """Merge features that share a non-empty code (shapeISO) and name.

    geoBoundaries sometimes splits one unit into several features (e.g.
    Mazandaran, IR-21, in the IRN ADM1 file). Features *without* a code are
    kept apart here, because the same name can exist in different provinces
    (23 district names repeat in Turkey). The importer merges code-less
    features with the same name only once it knows they share a parent (see
    ``importer.merge_same_parent``).
    """
    groups: OrderedDict[tuple[str, str, int], MergedFeature] = OrderedDict()
    for i, f in enumerate(features):
        p = f.get("properties") or {}
        name = (p.get("shapeName") or "").strip()
        code = (p.get("shapeISO") or "").strip()
        if not name or not f.get("geometry"):
            raise SourceError(f"feature without name or geometry: {p}")
        key = (name, code, 0 if code else i)
        mf = groups.get(key)
        if mf is None:
            mf = groups[key] = MergedFeature(name=name, code=code, refs=[], geometries=[])
        mf.refs.append(str(p.get("shapeID", "")))
        mf.geometries.append(f["geometry"])
    return list(groups.values())


def check_count(src: LevelSource, raw_count: int, merged_count: int) -> None:
    """Fail loudly if a source does not have the number of units we verified."""
    lo, hi = src.expected_units - src.tolerance, src.expected_units + src.tolerance
    if not lo <= merged_count <= hi:
        raise SourceError(
            f"{src.country} level {src.level}: expected {src.expected_units}"
            f" (±{src.tolerance}) units, source has {merged_count}"
            f" (raw features: {raw_count}). Check the source and update"
            f" config/gazetteer_sources.yaml and the ADR before importing."
        )


def parse_geojson(body: bytes) -> list[dict[str, Any]]:
    data = json.loads(body)
    if data.get("type") != "FeatureCollection":
        raise SourceError("not a GeoJSON FeatureCollection")
    return list(data["features"])
