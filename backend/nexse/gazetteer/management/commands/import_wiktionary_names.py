"""Kurmanji place names from Wîkîferheng (ku.wiktionary.org, CC BY-SA 4.0).

    python manage.py import_wiktionary_names --gazetteer-version 2026.12-1
    python manage.py import_wiktionary_names --gazetteer-version 2026.12-1 --offline

Headwords from the province / district / town categories are matched to our
units through their translation tables. Only unique matches are stored, as
accepted Kurmanji names; on the map they take precedence over Wikidata labels
(see ``nexse.gazetteer.names``). A name a moderator rejected stays rejected.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q

from nexse.core.models import Variety
from nexse.gazetteer import wiktionary as wk
from nexse.gazetteer.models import (
    District,
    GazetteerSource,
    GazetteerVersion,
    NameSource,
    NameStatus,
    PlaceName,
    Province,
)
from nexse.gazetteer.sources import SourceError, fetch

BATCH = 50


class Command(BaseCommand):
    help = "Import Kurmanji place names from Wîkîferheng (ku.wiktionary.org)."

    def add_arguments(self, parser):  # type: ignore[no-untyped-def]
        parser.add_argument("--gazetteer-version", required=True)
        parser.add_argument("--country", action="append", help="TR, IR, IQ, SY (default: all)")
        parser.add_argument("--cache-dir", default=settings.NEXSE["GAZETTEER_CACHE_DIR"])
        parser.add_argument("--offline", action="store_true")
        parser.add_argument("--reset", action="store_true", help="Remove earlier Wîkîferheng names first")

    def _json(self, url: str, opts: dict, digest: hashlib._Hash) -> dict:  # type: ignore[type-arg]
        try:
            body, _ = fetch(url, Path(opts["cache_dir"]), opts["offline"])
        except SourceError as e:
            raise CommandError(str(e)) from e
        digest.update(body)
        return json.loads(body)

    def _entries(self, opts: dict, digest: hashlib._Hash) -> list[wk.Entry]:  # type: ignore[type-arg]
        kinds: dict[str, set[str]] = {}
        for kind, category in wk.CATEGORIES.items():
            cont = ""
            while True:
                titles, cont = wk.parse_members(self._json(wk.members_url(category, cont), opts, digest))
                for t in titles:
                    kinds.setdefault(t, set()).add(kind)
                if not cont:
                    break
        titles = sorted(kinds)
        entries = []
        for i in range(0, len(titles), BATCH):
            pages = wk.parse_contents(self._json(wk.content_url(titles[i : i + BATCH]), opts, digest))
            for title, (text, rev) in pages.items():
                e = wk.parse_entry(title, text, kinds.get(title, set()), rev)
                if e:
                    entries.append(e)
        return entries

    def handle(self, *args, **opts):  # type: ignore[no-untyped-def]
        try:
            version = GazetteerVersion.objects.get(version=opts["gazetteer_version"])
        except GazetteerVersion.DoesNotExist as e:
            raise CommandError("unknown gazetteer version") from e
        kmr = Variety.objects.filter(code="kmr").first()
        if kmr is None:
            raise CommandError("variety kmr is missing")
        digest = hashlib.sha256()
        entries = self._entries(opts, digest)
        self.stdout.write(f"Wîkîferheng: {len(entries)} Kurmanji place entries")
        for code in [c.upper() for c in (opts["country"] or wk.COUNTRY_LANGS)]:
            if code not in wk.COUNTRY_LANGS:
                raise CommandError(f"unsupported country {code}")
            with transaction.atomic():
                if opts["reset"]:
                    PlaceName.objects.filter(source=NameSource.WIKTIONARY).filter(
                        Q(province__country_id=code) | Q(district__country_id=code)
                    ).delete()
                stats = self._import(code, entries, kmr)
                GazetteerSource.objects.create(
                    gazetteer_version=version,
                    name=f"Wîkîferheng place names {code}",
                    kind="wiktionary-names",
                    country_code=code,
                    url=wk.PAGE_URL,
                    license=wk.LICENSE,
                    license_url=wk.LICENSE_URL,
                    attribution="Wîkîferheng (ku.wiktionary.org) contributors",
                    checksum_sha256=digest.hexdigest(),
                    unit_count=stats["provinces"] + stats["districts"],
                    metadata={"stats": dict(stats), "categories": list(wk.CATEGORIES.values())},
                )
            self.stdout.write(f"{code}: {dict(sorted(stats.items()))}")

    def _import(self, code: str, entries: list[wk.Entry], kmr: Variety) -> Counter[str]:
        stats: Counter[str] = Counter()
        provinces = {p.id: p for p in Province.objects.filter(country_id=code, superseded_in__isnull=True)}
        prov_keys = [
            wk.UnitKeys(p.id, frozenset(wk.unit_keys(p)), by_lang=wk.lang_keys(p, code))
            for p in provinces.values()
        ]
        prov_hits = wk.match(entries, prov_keys, code, prefer=("province", "town"))
        province_of_entry = {e.title: uid for uid, e in prov_hits.items()}

        districts = {d.id: d for d in District.objects.filter(country_id=code, superseded_in__isnull=True)}
        dist_keys = [
            wk.UnitKeys(d.id, frozenset(wk.unit_keys(d)), d.province_id, wk.lang_keys(d, code))
            for d in districts.values()
        ]
        dist_hits = wk.match(
            entries, dist_keys, code, prefer=("district", "town"), province_of_entry=province_of_entry
        )

        for uid, e in prov_hits.items():
            self._apply(provinces[uid], e, kmr, level=1, stats=stats)
            stats["provinces"] += 1
        for uid, e in dist_hits.items():
            self._apply(districts[uid], e, kmr, level=2, stats=stats)
            stats["districts"] += 1
        return stats

    def _apply(self, unit, e: wk.Entry, kmr: Variety, level: int, stats: Counter[str]) -> None:  # type: ignore[no-untyped-def]
        name, created = PlaceName.objects.get_or_create(
            province=unit if level == 1 else None,
            district=unit if level == 2 else None,
            variety=kmr,
            script="latn",
            name=e.title,
            defaults={
                "source": NameSource.WIKTIONARY,
                "source_ref": f"wiktionary:{e.title}",
                "status": NameStatus.ACCEPTED,
            },
        )
        if created:
            stats["new names"] += 1
        elif name.status == NameStatus.PENDING:
            # The same name from another source (kept as its source), confirmed here.
            name.status = NameStatus.ACCEPTED
            name.save(update_fields=["status"])
            stats["confirmed pending"] += 1
        else:
            stats["already known"] += 1
        unit.refresh_search_text()
        unit.save(update_fields=["search_text"])
