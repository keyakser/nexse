"""Place names in all UI languages from existing Wikidata labels.

    python manage.py import_wikidata_names --gazetteer-version 2026.12-1
    python manage.py import_wikidata_names --gazetteer-version 2026.12-1 --offline

Wikidata (CC0) is queried once per country and level; responses are cached so
the import is reproducible offline. Nothing is translated: units without a
label in some language keep their official name there. Kurdish names that are
not an exact match go to the moderator review queue as *pending*.
"""

from __future__ import annotations

import json
import urllib.parse
from collections import Counter, defaultdict
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q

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
from nexse.gazetteer.sources import SourceError, fetch
from nexse.gazetteer.wikidata import (
    CLASSES,
    SPARQL_URL,
    WdUnit,
    display_names,
    iso_key,
    kurdish_names,
    match_district,
    parse,
    query,
)


class Command(BaseCommand):
    help = "Import existing place-name labels (Kurdish, Turkish, English, Arabic, Persian) from Wikidata."

    def add_arguments(self, parser):  # type: ignore[no-untyped-def]
        parser.add_argument("--gazetteer-version", required=True)
        parser.add_argument("--country", action="append", help="TR, IR, IQ, SY (default: all)")
        parser.add_argument("--cache-dir", default=settings.NEXSE["GAZETTEER_CACHE_DIR"])
        parser.add_argument("--offline", action="store_true")
        parser.add_argument(
            "--reset", action="store_true", help="Remove earlier Wikidata names for these countries first"
        )

    def _get(self, country: str, level: int, opts: dict) -> tuple[dict[str, WdUnit], str, str]:  # type: ignore[type-arg]
        q = query(country, level)
        try:
            body, sha = fetch(
                SPARQL_URL,
                Path(opts["cache_dir"]),
                opts["offline"],
                data=urllib.parse.urlencode({"query": q}).encode(),
                cache_key=f"{SPARQL_URL}&{q}",
            )
        except SourceError as e:
            raise CommandError(str(e)) from e
        return parse(json.loads(body)), sha, q

    def handle(self, *args, **opts):  # type: ignore[no-untyped-def]
        try:
            version = GazetteerVersion.objects.get(version=opts["gazetteer_version"])
        except GazetteerVersion.DoesNotExist as e:
            raise CommandError("unknown gazetteer version") from e
        varieties = {v.code: v for v in Variety.objects.all()}
        for code in [c.upper() for c in (opts["country"] or CLASSES)]:
            if code not in CLASSES:
                raise CommandError(f"no Wikidata classes configured for {code}")
            provs, sha1, q1 = self._get(code, 1, opts)
            dists, sha2, q2 = self._get(code, 2, opts)
            with transaction.atomic():  # one country at a time: a later failure keeps earlier ones
                if opts["reset"]:
                    self._reset(code)
                stats = self._import(code, version, varieties, provs, dists, (sha1, q1), (sha2, q2))
            self.stdout.write(f"{code}: {dict(sorted(stats.items()))}")

    def _import(self, code, version, varieties, provs, dists, src1, src2) -> Counter[str]:  # type: ignore[no-untyped-def]
        stats: Counter[str] = Counter()
        sha1, q1 = src1
        sha2, q2 = src2
        by_iso = {iso_key(u.iso): u for u in provs.values() if u.iso}
        children: dict[str, list[WdUnit]] = defaultdict(list)
        for d in dists.values():
            for p in d.parents:
                children[p].append(d)

        for prov in Province.objects.filter(country_id=code, superseded_in__isnull=True):
            # Match by name: ISO codes from boundary sources can be outdated
            # (Iran renumbered its provinces), so a code alone is never trusted.
            names = [prov.official_name_latin, prov.official_name]
            m = match_district(names, list(provs.values()))
            iso_wd = by_iso.get(iso_key(prov.source_code)) if prov.source_code else None
            if m is None and iso_wd is not None:
                m = match_district(names, [iso_wd])  # the code may break a tie
            if m is None:
                stats["L1 unmatched"] += 1
                continue
            wd = m.unit
            stats[f"L1 {'exact' if m.exact else 'fuzzy'}"] += 1
            self._apply(prov, wd, exact=m.exact, level=1, varieties=varieties, stats=stats)
            pool = children.get(wd.qid, [])
            for dist in District.objects.filter(province=prov, superseded_in__isnull=True):
                m = match_district([dist.official_name_latin, dist.official_name], pool)
                if m is None:
                    stats["L2 unmatched"] += 1
                    continue
                stats[f"L2 {'exact' if m.exact else 'fuzzy'}"] += 1
                self._apply(dist, m.unit, exact=m.exact, level=2, varieties=varieties, stats=stats)

        for level, sha, q, n in ((1, sha1, q1, len(provs)), (2, sha2, q2, len(dists))):
            GazetteerSource.objects.create(
                gazetteer_version=version,
                name=f"Wikidata labels {code} level {level}",
                kind="wikidata-names",
                country_code=code,
                level=level,
                url="https://query.wikidata.org/",
                license="CC0-1.0",
                license_url="https://creativecommons.org/publicdomain/zero/1.0/",
                attribution="Wikidata contributors",
                checksum_sha256=sha,
                unit_count=n,
                metadata={"query": q, "stats": dict(stats)},
            )
        return stats

    def _reset(self, code: str) -> None:
        PlaceName.objects.filter(source=NameSource.WIKIDATA).filter(
            Q(province__country_id=code) | Q(district__country_id=code)
        ).delete()
        for model in (Province, District):
            for u in model.objects.filter(country_id=code).exclude(wikidata_id=""):
                local = (u.display_names or {}).get("fa" if code == "IR" else "ar")
                if code in ("IR", "IQ", "SY") and local and u.official_name == local:
                    u.official_name = ""
                u.display_names, u.wikidata_id = {}, ""
                u.save(update_fields=["official_name", "display_names", "wikidata_id"])
                u.refresh_search_text()
                u.save(update_fields=["search_text"])

    def _apply(self, unit, wd: WdUnit, exact: bool, level: int, varieties, stats: Counter[str]) -> None:  # type: ignore[no-untyped-def]
        fields = ["search_text"]
        if exact:
            unit.display_names = {**(unit.display_names or {}), **display_names(wd)}
            unit.wikidata_id = wd.qid
            fields += ["display_names", "wikidata_id"]
            stats["display names"] += len(display_names(wd))
            # Fill the official-script name for IQ/SY (Arabic) and IR (Persian) if missing.
            local = unit.display_names.get("fa" if unit.country_id == "IR" else "ar")
            if unit.country_id in ("IQ", "SY", "IR") and not unit.official_name and local:
                unit.official_name = local
                fields.append("official_name")
        for cand in kurdish_names(wd, exact):
            if cand.variety not in varieties:
                continue
            _, created = PlaceName.objects.get_or_create(
                province=unit if level == 1 else None,
                district=unit if level == 2 else None,
                variety=varieties[cand.variety],
                script=cand.script,
                name=cand.name,
                defaults={
                    "source": NameSource.WIKIDATA,
                    "source_ref": f"wikidata:{wd.qid}",
                    "status": NameStatus.ACCEPTED if cand.auto_accept else NameStatus.PENDING,
                },
            )
            if created:
                stats[f"kurdish {'accepted' if cand.auto_accept else 'pending'}"] += 1
        unit.refresh_search_text()
        unit.save(update_fields=fields)
