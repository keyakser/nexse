"""Import provinces and districts for all configured countries.

    python manage.py import_gazetteer --gazetteer-version 2026.12-1
    python manage.py import_gazetteer --gazetteer-version 2026.12-1 --offline   # cache only

Sources, pinned URLs, licences and expected unit counts live in
config/gazetteer_sources.yaml. See docs/decisions/0003-gazetteer-sources.md.
"""

from __future__ import annotations

from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from nexse.gazetteer.focus import sync_focus_regions
from nexse.gazetteer.importer import import_country
from nexse.gazetteer.models import Country, GazetteerVersion
from nexse.gazetteer.sources import SourceError, load_config


class Command(BaseCommand):
    help = "Import administrative boundaries (province + district) into the gazetteer."

    def add_arguments(self, parser):  # type: ignore[no-untyped-def]
        parser.add_argument("--gazetteer-version", required=True, help="e.g. 2026.12-1")
        parser.add_argument("--country", action="append", help="Only these ISO2 codes")
        parser.add_argument("--config", default=settings.NEXSE["GAZETTEER_SOURCES_FILE"])
        parser.add_argument("--cache-dir", default=settings.NEXSE["GAZETTEER_CACHE_DIR"])
        parser.add_argument("--offline", action="store_true", help="Use cached files only")
        parser.add_argument("--notes", default="")

    def handle(self, *args, **opts):  # type: ignore[no-untyped-def]
        cfg = load_config(opts["config"])
        wanted = [c.upper() for c in (opts["country"] or cfg.keys())]
        if GazetteerVersion.objects.filter(version=opts["gazetteer_version"]).exists():
            raise CommandError(f"gazetteer version {opts['gazetteer_version']} already exists")
        version = GazetteerVersion.objects.create(version=opts["gazetteer_version"], notes=opts["notes"])
        for code in wanted:
            if code not in cfg:
                raise CommandError(f"{code} is not in {opts['config']}")
            try:
                country = Country.objects.get(code=code)
            except Country.DoesNotExist as e:
                raise CommandError(f"country {code} missing; run migrations first") from e
            try:
                reports = import_country(
                    country, cfg[code].levels, version, Path(opts["cache_dir"]), opts["offline"]
                )
            except SourceError as e:
                raise CommandError(str(e)) from e
            for r in reports:
                self.stdout.write(
                    f"{r.country} L{r.level}: {r.units} units ({r.raw_features} raw features),"
                    f" {r.created} new, {r.updated} matched, {r.superseded} superseded"
                )
        unmatched = sync_focus_regions(settings.NEXSE["FOCUS_REGIONS_FILE"])
        for u in unmatched:
            self.stderr.write(self.style.WARNING(f"focus_regions.yaml: no match for {u}"))
        self.stdout.write(self.style.SUCCESS(f"gazetteer {version} imported"))
