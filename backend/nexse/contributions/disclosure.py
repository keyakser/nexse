"""Apply the k-anonymity rule (nexse.lib.kanon) to the database.

``recompute()`` refreshes the cached counts and ``is_public`` flags on
districts and provinces. It runs after every approval and every withdrawal.
``level_for()`` then decides, per contributor, how precisely their recordings
may be shown or released.
"""

from __future__ import annotations

from django.conf import settings
from django.core.cache import cache
from django.db import transaction

from nexse.contributions.models import Contributor, Recording
from nexse.gazetteer.models import District, Province
from nexse.lib.kanon import DISTRICT, HIDDEN, PROVINCE, Placement, district_counts, province_counts


def k() -> int:
    return int(settings.NEXSE["K_MIN_CONTRIBUTORS"])


def approved_placements() -> list[Placement]:
    rows = (
        Contributor.objects.filter(recordings__status=Recording.Status.APPROVED)
        .values_list("id", "province_id", "district_id")
        .distinct()
    )
    return [Placement(c, p, d) for c, p, d in rows]


@transaction.atomic
def recompute() -> None:
    placements = approved_placements()
    dc = district_counts(placements)
    pc = province_counts(placements)
    threshold = k()
    District.objects.exclude(id__in=dc.keys()).update(approved_contributor_count=0, is_public=False)
    Province.objects.exclude(id__in=pc.keys()).update(approved_contributor_count=0, is_public=False)
    for did, n in dc.items():
        District.objects.filter(id=did).update(approved_contributor_count=n, is_public=n >= threshold)
    for pid, n in pc.items():
        Province.objects.filter(id=pid).update(approved_contributor_count=n, is_public=n >= threshold)
    bump_version()


VERSION_KEY = "atlas:version"


def bump_version() -> None:
    """Invalidate cached public map responses."""
    try:
        cache.incr(VERSION_KEY)
    except ValueError:
        cache.set(VERSION_KEY, 1, None)


def version() -> int:
    return int(cache.get_or_set(VERSION_KEY, 1, None) or 1)


def level_for(contributor: Contributor) -> str:
    """DISTRICT, PROVINCE or HIDDEN, from the cached flags."""
    if contributor.district_id and contributor.district.is_public:
        return DISTRICT
    if contributor.province.is_public:
        return PROVINCE
    return HIDDEN
