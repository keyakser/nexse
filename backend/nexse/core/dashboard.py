"""Admin dashboard figures.

Only counts derived from the data itself (recordings, reviews, members …).
Nexşe has no page-view or visitor tracking, so there is nothing about visits
to show, by design (PRIVACY.md, ADR 0006).
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Any

from django.db.models import Count
from django.db.models.functions import TruncDate
from django.urls import reverse
from django.utils import timezone

from nexse.contributions.models import Contributor, Recording, Suggestion, WithdrawalTombstone
from nexse.core.models import AuditLog
from nexse.gazetteer.models import District, NameStatus, PlaceName, Province
from nexse.members.models import Member
from nexse.validation.models import Flag, Review

DAYS = 30
CHART_W, CHART_H = 300, 64


@dataclass
class Series:
    key: str
    label: str
    total: int
    days: list[tuple[datetime.date, int]]
    bars: list[dict[str, Any]]


def _daily(qs: Any, field: str, start: datetime.date) -> dict[datetime.date, int]:
    rows = (
        qs.filter(**{f"{field}__date__gte": start})
        .annotate(day=TruncDate(field))
        .values("day")
        .annotate(n=Count("pk"))
    )
    return {r["day"]: r["n"] for r in rows}


def _series(key: str, label: str, qs: Any, field: str, today: datetime.date) -> Series:
    start = today - datetime.timedelta(days=DAYS - 1)
    counts = _daily(qs, field, start)
    days = [(start + datetime.timedelta(days=i), 0) for i in range(DAYS)]
    days = [(d, counts.get(d, 0)) for d, _ in days]
    top = max([n for _, n in days] + [1])
    step = CHART_W / DAYS
    bars = []
    for i, (d, n) in enumerate(days):
        h = round(n / top * (CHART_H - 4), 1) if n else 0
        bars.append(
            {
                "x": round(i * step + 1, 1),
                "w": round(step - 2, 1),
                "y": round(CHART_H - h, 1),
                "h": h,
                "day": d,
                "n": n,
            }
        )
    return Series(key, label, sum(n for _, n in days), days, bars)


def _url(name: str, query: str = "") -> str:
    return reverse(f"admin:{name}") + (f"?{query}" if query else "")


def context() -> dict[str, Any]:
    today = timezone.localdate()
    rec = Recording.objects.all()
    totals = [
        {"label": "Recordings", "value": rec.count(), "url": _url("contributions_recording_changelist")},
        {
            "label": "Approved",
            "value": rec.filter(status=Recording.Status.APPROVED).count(),
            "url": _url("contributions_recording_changelist", "status__exact=approved"),
        },
        {
            "label": "Contributors",
            "value": Contributor.objects.count(),
            "url": _url("contributions_contributor_changelist"),
        },
        {"label": "Members", "value": Member.objects.count(), "url": _url("members_member_changelist")},
        {"label": "Reviews", "value": Review.objects.count(), "url": _url("validation_review_changelist")},
        {
            "label": "Public places",
            "value": District.objects.filter(is_public=True, superseded_in__isnull=True).count(),
            "url": _url("gazetteer_district_changelist", "is_public__exact=1"),
        },
        {"label": "Withdrawals", "value": WithdrawalTombstone.objects.count(), "url": ""},
    ]
    queues = [
        {
            "label": "Recordings awaiting review",
            "value": rec.filter(status=Recording.Status.PENDING).count(),
            "url": _url("contributions_recording_changelist", "status__exact=pending"),
        },
        {
            "label": "Open flags",
            "value": Flag.objects.filter(status=Flag.Status.OPEN).count(),
            "url": _url("validation_flag_changelist", "status__exact=open"),
        },
        {
            "label": "Place names to check",
            "value": PlaceName.objects.filter(status=NameStatus.PENDING).count(),
            "url": _url("gazetteer_placename_changelist", "status__exact=pending"),
        },
        {
            "label": "New suggestions",
            "value": Suggestion.objects.filter(status=Suggestion.Status.NEW).count(),
            "url": _url("contributions_suggestion_changelist", "status__exact=new"),
        },
        {
            "label": "Provinces without a Kurdish name",
            "value": Province.objects.filter(superseded_in__isnull=True)
            .exclude(names__status=NameStatus.ACCEPTED)
            .distinct()
            .count(),
            "url": _url("gazetteer_province_changelist", "kurdish_name=missing"),
        },
    ]
    series = [
        _series("recordings", "Recordings", rec, "created_at", today),
        _series("reviews", "Reviews", Review.objects.all(), "created_at", today),
        _series("contributors", "New contributors", Contributor.objects.all(), "created_at", today),
        _series("members", "New members", Member.objects.all(), "created_at", today),
    ]
    status_mix = list(rec.values("status").annotate(n=Count("pk")).order_by("-n"))
    labels = dict(Recording.Status.choices)
    total = sum(r["n"] for r in status_mix) or 1
    mix, offset = [], 0.0
    for r in status_mix:
        pct = r["n"] * 100 / total
        mix.append(
            {
                "label": labels.get(r["status"], r["status"]),
                "key": r["status"],
                "n": r["n"],
                "pct": round(pct),
                "offset": round(offset, 2),
                "width": round(pct, 2),
            }
        )
        offset += pct
    recent = list(AuditLog.objects.select_related("actor").order_by("-created_at")[:12])
    return {
        "totals": totals,
        "queues": queues,
        "series": series,
        "mix": mix,
        "recent": recent,
        "days": DAYS,
        "chart_w": CHART_W,
        "chart_h": CHART_H,
        "audit_url": _url("core_auditlog_changelist"),
    }
