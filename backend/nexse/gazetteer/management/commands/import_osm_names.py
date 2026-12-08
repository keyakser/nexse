"""Seed Kurdish (and official-script) names from OpenStreetMap tags.

    python manage.py import_osm_names --gazetteer-version 2026.12-1
    python manage.py import_osm_names --gazetteer-version 2026.12-1 --offline

The Overpass response is cached so the import is reproducible. Every name is
stored with its OSM relation id. Unclear matches are left *pending* for
moderators; units without any accepted Kurdish name appear in the
"missing Kurdish name" queue in the admin.
"""

from __future__ import annotations

import json
import urllib.parse
from collections import Counter
from pathlib import Path

from django.conf import settings
from django.contrib.gis.geos import Point
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from nexse.core.models import Variety
from nexse.gazetteer.models import (
    District,
    GazetteerSource,
    GazetteerVersion,
    NameSource,
    NameStatus,
    PlaceName,
    Province,
)
from nexse.gazetteer.osm import (
    OVERPASS_URL,
    kurdish_names,
    local_official_name,
    overpass_query,
    parse_overpass,
    same_unit,
)
from nexse.gazetteer.sources import SourceError, fetch, load_config


class Command(BaseCommand):
    help = "Import existing Kurdish place names from OSM name:ku/ckb/diq tags."

    def add_arguments(self, parser):  # type: ignore[no-untyped-def]
        parser.add_argument("--gazetteer-version", required=True, help="Existing gazetteer version")
        parser.add_argument("--country", action="append")
        parser.add_argument("--config", default=settings.NEXSE["GAZETTEER_SOURCES_FILE"])
        parser.add_argument("--cache-dir", default=settings.NEXSE["GAZETTEER_CACHE_DIR"])
        parser.add_argument("--offline", action="store_true")

    @transaction.atomic
    def handle(self, *args, **opts):  # type: ignore[no-untyped-def]
        try:
            version = GazetteerVersion.objects.get(version=opts["gazetteer_version"])
        except GazetteerVersion.DoesNotExist as e:
            raise CommandError("unknown gazetteer version") from e
        cfg = load_config(opts["config"])
        varieties = {v.code: v for v in Variety.objects.all()}
        for code in [c.upper() for c in (opts["country"] or cfg.keys())]:
            levels = cfg[code].osm_admin_levels
            if not levels:
                self.stderr.write(f"{code}: no osm_admin_levels configured, skipped")
                continue
            query = overpass_query(code, [x for v in levels.values() for x in v])
            try:
                body, sha = fetch(
                    OVERPASS_URL,
                    Path(opts["cache_dir"]),
                    opts["offline"],
                    data=urllib.parse.urlencode({"data": query}).encode(),
                    cache_key=f"{OVERPASS_URL}?{query}",
                )
            except SourceError as e:
                raise CommandError(str(e)) from e
            units = parse_overpass(json.loads(body))
            stats: Counter[str] = Counter()
            for osm in units:
                level = next((lvl for lvl, osm_lvls in levels.items() if osm.admin_level in osm_lvls), None)
                if level is None:
                    continue
                model = Province if level == 1 else District
                pt = Point(osm.lon, osm.lat, srid=4326)
                unit = model.objects.filter(
                    country_id=code, superseded_in__isnull=True, geom__contains=pt
                ).first()
                if unit is None:
                    stats[f"L{level} no unit"] += 1
                    continue
                matched = same_unit(osm, [unit.official_name_latin, unit.official_name])
                stats[f"L{level} {'matched' if matched else 'unclear'}"] += 1
                if matched and not unit.official_name:
                    local = local_official_name(osm, code)
                    if local:
                        unit.official_name = local
                for cand in kurdish_names(osm, matched):
                    if cand.variety not in varieties:
                        continue
                    _, created = PlaceName.objects.get_or_create(
                        province=unit if level == 1 else None,
                        district=unit if level == 2 else None,
                        variety=varieties[cand.variety],
                        script=cand.script,
                        name=cand.name,
                        defaults={
                            "source": NameSource.OSM,
                            "source_ref": osm.ref,
                            "status": NameStatus.ACCEPTED if cand.auto_accept else NameStatus.PENDING,
                        },
                    )
                    stats["names created" if created else "names existing"] += 1
                unit.refresh_search_text()
                unit.save(update_fields=["official_name", "search_text"])
            GazetteerSource.objects.create(
                gazetteer_version=version,
                name=f"OpenStreetMap names {code}",
                kind="osm-names",
                country_code=code,
                url=OVERPASS_URL,
                license="ODbL-1.0",
                license_url="https://opendatacommons.org/licenses/odbl/1-0/",
                attribution="© OpenStreetMap contributors",
                checksum_sha256=sha,
                unit_count=len(units),
                metadata={"query": query, "stats": dict(stats)},
            )
            self.stdout.write(f"{code}: {dict(stats)}")
