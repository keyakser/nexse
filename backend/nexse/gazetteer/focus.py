"""Apply config/focus_regions.yaml (maintained by the project team).

Focus only changes the default map view and the "suggested" list in the
picker. Every unit of every country stays selectable.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from django.db import transaction

from nexse.gazetteer.models import District, Province
from nexse.lib.textfold import fold


def _names(entry: Any) -> tuple[str, list[str]]:
    """An entry is a name, or {name, source_names: [...]} for spelling aliases."""
    if isinstance(entry, str):
        return entry, [entry]
    return entry["name"], [entry["name"], *entry.get("source_names", [])]


def _find(qs, names: list[str]):  # type: ignore[no-untyped-def]
    keys = {fold(n) for n in names}
    return [u for u in qs if fold(u.official_name_latin) in keys or fold(u.official_name) in keys]


@transaction.atomic
def sync_focus_regions(path: str | Path) -> list[str]:
    """Set ``is_focus`` from the YAML file. Returns entries that matched nothing."""
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    Province.objects.update(is_focus=False)
    District.objects.update(is_focus=False)
    unmatched: list[str] = []
    for code, c in (data.get("countries") or {}).items():
        provinces = list(Province.objects.filter(country_id=code, superseded_in__isnull=True))
        for entry in c.get("provinces") or []:
            label, names = _names(entry)
            found = _find(provinces, names)
            if not found:
                unmatched.append(f"{code} province {label}")
            for p in found:
                p.is_focus = True
                p.save(update_fields=["is_focus"])
                District.objects.filter(province=p).update(is_focus=True)
        for entry in c.get("districts") or []:
            plabel, pnames = _names(entry["province"])
            parents = _find(provinces, pnames)
            if not parents:
                unmatched.append(f"{code} province {plabel}")
                continue
            for d_entry in entry.get("districts") or []:
                dlabel, dnames = _names(d_entry)
                dqs = District.objects.filter(province__in=parents, superseded_in__isnull=True)
                found_d = _find(dqs, dnames)
                if not found_d:
                    unmatched.append(f"{code} district {plabel}/{dlabel}")
                for d in found_d:
                    d.is_focus = True
                    d.save(update_fields=["is_focus"])
                # A province with focus districts is suggested, but its other
                # districts are not.
                for p in parents:
                    p.is_focus = True
                    p.save(update_fields=["is_focus"])
    return unmatched
