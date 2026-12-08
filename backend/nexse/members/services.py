"""Accounts, community voting and the leaderboard."""

from __future__ import annotations

import datetime
import re
import uuid
from typing import Any

from django.conf import settings
from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, Q, QuerySet
from django.utils import timezone

from nexse.contributions.models import Contributor, Recording
from nexse.contributions.services import delete_contributor
from nexse.core.api import ApiError
from nexse.lib.textfold import nfc
from nexse.members.models import Member
from nexse.validation import services as review_svc
from nexse.validation.models import Review

USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,30}$")


def _clean_display_name(name: str) -> str:
    name = nfc(" ".join(name.split()))
    if not 2 <= len(name) <= 40:
        raise ApiError("display name must be 2–40 characters", 400, "invalid_display_name")
    if "@" in name or re.search(r"\d{6,}", name):
        raise ApiError(
            "display name must not contain an email address or phone number", 400, "invalid_display_name"
        )
    return name


@transaction.atomic
def signup(data: dict[str, Any]) -> Member:
    User = get_user_model()
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))
    if not USERNAME_RE.match(username):
        raise ApiError("username: 3–30 letters, digits, . _ -", 400, "invalid_username")
    if data.get("accept_rules") is not True:
        raise ApiError("please accept the community rules", 400, "rules_required")
    if User.objects.filter(username__iexact=username).exists():
        raise ApiError("this username is taken", 400, "username_taken")
    display = _clean_display_name(str(data.get("display_name") or username))
    if Member.objects.filter(display_name__iexact=display).exists():
        raise ApiError("this display name is taken", 400, "display_name_taken")
    user = User(username=username)
    try:
        password_validation.validate_password(password, user)
    except ValidationError as e:
        raise ApiError(" ".join(e.messages), 400, "weak_password") from e
    user.set_password(password)
    user.save()  # no email stored: accounts are deliberately minimal
    return Member.objects.create(
        user=user,
        display_name=display,
        show_on_leaderboard=data.get("show_on_leaderboard") is True,
        ui_language=str(data.get("ui_language", ""))[:8],
    )


def update(member: Member, data: dict[str, Any]) -> Member:
    if "display_name" in data:
        display = _clean_display_name(str(data["display_name"]))
        if Member.objects.filter(display_name__iexact=display).exclude(pk=member.pk).exists():
            raise ApiError("this display name is taken", 400, "display_name_taken")
        member.display_name = display
    if "show_on_leaderboard" in data:
        member.show_on_leaderboard = data["show_on_leaderboard"] is True
    if "ui_language" in data:
        member.ui_language = str(data["ui_language"])[:8]
    member.save()
    return member


def change_password(member: Member, old: str, new: str) -> None:
    user = member.user
    if not user.check_password(old):
        raise ApiError("current password is wrong", 400, "wrong_password")
    try:
        password_validation.validate_password(new, user)
    except ValidationError as e:
        raise ApiError(" ".join(e.messages), 400, "weak_password") from e
    user.set_password(new)
    user.save()


@transaction.atomic
def delete_account(member: Member, delete_recordings: bool) -> int:
    """Remove the account. Reviews stay (approvals must remain auditable) but
    point to an anonymised, disabled user. Recordings are deleted or unlinked."""
    n = 0
    contributors = list(member.contributions.all())
    if delete_recordings:
        for c in contributors:
            n += delete_contributor(c, action="account_deletion")
    else:
        Contributor.objects.filter(member=member).update(member=None)
    user = member.user
    member.delete()
    user.username = f"deleted-{uuid.uuid4().hex[:12]}"
    user.set_unusable_password()
    user.is_active = False
    user.first_name = user.last_name = user.email = ""
    user.save()
    return n


def stats(member: Member) -> dict[str, int]:
    recs = Recording.objects.filter(contributor__member=member)
    return {
        "recordings": recs.count(),
        "approved": recs.filter(status=Recording.Status.APPROVED).count(),
        "reviews": Review.objects.filter(reviewer=member.user).count(),
        "reviews_today": Review.objects.filter(
            reviewer=member.user, created_at__date=timezone.now().date()
        ).count(),
    }


# --- community review -----------------------------------------------------------


def queue(member: Member) -> QuerySet[Recording]:
    return review_svc.queue_for(member.user).exclude(contributor__member=member)


def vote(member: Member, recording: Recording, decision: str, reasons: list[str]) -> str:
    if stats(member)["reviews_today"] >= settings.NEXSE["MEMBER_DAILY_VOTES"]:
        raise ApiError("daily review limit reached, thank you!", 429, "rate_limited")
    if recording.contributor.member_id == member.pk:
        raise ApiError("you cannot review your own recordings", 403, "own_recording")
    try:
        return review_svc.review(recording, member.user, decision, reasons)
    except review_svc.ReviewError as e:
        raise ApiError(str(e), 400, "review_error") from e


# --- leaderboard -------------------------------------------------------------------

PERIODS = {"week": 7, "month": 30, "all": None}


def leaderboard(metric: str, period: str, limit: int = 25) -> list[dict[str, Any]]:
    """Top opted-in members. Only display names and counts, never places."""
    if metric not in ("recordings", "reviews") or period not in PERIODS:
        raise ApiError("unknown leaderboard")
    days = PERIODS[period]
    since = timezone.now() - datetime.timedelta(days=days) if days else None
    members = Member.objects.filter(show_on_leaderboard=True, user__is_active=True)
    if metric == "recordings":
        f = Q(contributions__recordings__status=Recording.Status.APPROVED)
        if since:
            f &= Q(contributions__recordings__approved_at__gte=since)
        qs = members.annotate(n=Count("contributions__recordings", filter=f))
    else:
        qs = members.annotate(
            n=Count(
                "user__reviews_made",
                filter=Q(user__reviews_made__created_at__gte=since) if since else None,
            )
        )
    rows = qs.filter(n__gt=0).order_by("-n", "created_at")[:limit]
    return [{"rank": i + 1, "display_name": m.display_name, "count": m.n} for i, m in enumerate(rows)]
