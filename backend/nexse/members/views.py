"""JSON API for members: auth, profile, community review, leaderboard, stats."""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.db.models import Sum
from django.http import FileResponse, Http404, HttpRequest
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST

from nexse.atlas.views import _prompt, public_recordings
from nexse.contributions.models import Contributor, Recording
from nexse.contributions.services import audio_storage
from nexse.core import ratelimit
from nexse.core.api import ApiError, api_view, json_body, req_bool
from nexse.gazetteer.models import District, Province
from nexse.members import services as svc
from nexse.members.models import Member
from nexse.validation import services as review_svc
from nexse.validation.models import Review


def _member(request: HttpRequest) -> Member:
    if not request.user.is_authenticated:
        raise ApiError("please log in", 401, "unauthorized")
    try:
        return request.user.member  # type: ignore[union-attr]
    except Member.DoesNotExist as e:
        raise ApiError("this account has no member profile", 403, "no_member") from e


def _me(request: HttpRequest) -> dict[str, Any]:
    if not request.user.is_authenticated or not hasattr(request.user, "member"):
        return {"authenticated": False}
    m = request.user.member  # type: ignore[union-attr]
    return {
        "authenticated": True,
        "display_name": m.display_name,
        "show_on_leaderboard": m.show_on_leaderboard,
        "ui_language": m.ui_language,
        "is_reviewer": any(review_svc.has_role(request.user, r) for r in review_svc.REVIEW_ROLES),
        "stats": svc.stats(m),
        "daily_votes": settings.NEXSE["MEMBER_DAILY_VOTES"],
    }


@require_POST
@api_view
def signup(request: HttpRequest) -> dict[str, Any]:
    ratelimit.hit("signup", "global", limit=30, window=3600)
    member = svc.signup(json_body(request))
    login(request, member.user, backend="django.contrib.auth.backends.ModelBackend")
    return _me(request)


@require_POST
@api_view
def login_view(request: HttpRequest) -> dict[str, Any]:
    data = json_body(request)
    username = str(data.get("username", "")).strip()
    ratelimit.hit("login", username.lower(), limit=10, window=900)
    user = authenticate(request, username=username, password=str(data.get("password", "")))
    if user is None or not hasattr(user, "member"):
        raise ApiError("wrong username or password", 400, "bad_credentials")
    login(request, user)
    return _me(request)


@require_POST
@api_view
def logout_view(request: HttpRequest) -> dict[str, Any]:
    logout(request)
    return {"authenticated": False}


@api_view
def me(request: HttpRequest) -> dict[str, Any]:
    if request.method == "POST":
        svc.update(_member(request), json_body(request))
    return _me(request)


@require_POST
@api_view
def password(request: HttpRequest) -> dict[str, Any]:
    data = json_body(request)
    m = _member(request)
    svc.change_password(m, str(data.get("old", "")), str(data.get("new", "")))
    login(request, m.user, backend="django.contrib.auth.backends.ModelBackend")
    return {"ok": True}


@require_POST
@api_view
def delete(request: HttpRequest) -> dict[str, Any]:
    data = json_body(request)
    m = _member(request)
    if not m.user.check_password(str(data.get("password", ""))):
        raise ApiError("password is wrong", 400, "wrong_password")
    n = svc.delete_account(m, req_bool(data, "delete_recordings"))
    logout(request)
    return {"deleted_recordings": n}


# --- community review ------------------------------------------------------------


def _place(c: Contributor) -> dict[str, str]:
    def name(u: Province | District | None) -> str:
        return (u.official_name or u.official_name_latin) if u else ""

    return {"province": name(c.province), "district": name(c.district), "country": c.country_id}


@api_view
def review_next(request: HttpRequest) -> dict[str, Any]:
    m = _member(request)
    q = svc.queue(m)
    rec = q.select_related(
        "prompt__concept", "contributor__province", "contributor__district", "contributor__variety"
    ).first()
    base = {"remaining": q.count(), "stats": svc.stats(m), "reasons": review_svc.REJECT_REASONS}
    if rec is None:
        return base | {"recording": None}
    return base | {
        "recording": {
            "id": str(rec.id),
            "audio": f"/api/v1/review/{rec.id}/audio",
            "kind": rec.kind,
            "prompt": _prompt(rec.prompt) if rec.prompt else None,
            "topic": rec.free_speech_topic,
            "local_alternative": rec.is_local_alternative,
            "written_form": rec.local_written_form,
            "variety": rec.contributor.variety.code,
            "place": _place(rec.contributor),
            "duration_ms": rec.duration_ms,
        }
    }


@require_POST
@api_view
def review_vote(request: HttpRequest, pk: str) -> dict[str, Any]:
    m = _member(request)
    rec = get_object_or_404(Recording, pk=pk)
    data = json_body(request)
    reasons = data.get("reasons") or []
    if not isinstance(reasons, list):
        raise ApiError("reasons must be a list")
    if flag := data.get("flag"):
        try:
            review_svc.raise_flag(rec, m.user, str(flag), str(data.get("flag_note", ""))[:500])
        except review_svc.ReviewError as e:
            raise ApiError(str(e)) from e
    status = svc.vote(m, rec, str(data.get("decision", "")), [str(r) for r in reasons])
    return {"status": status}


def review_audio(request: HttpRequest, pk: str) -> FileResponse:
    if not request.user.is_authenticated or not hasattr(request.user, "member"):
        raise Http404
    rec = get_object_or_404(Recording, pk=pk, kind__in=review_svc.REVIEWABLE_KINDS)
    if not rec.stream_key:
        raise Http404
    resp = FileResponse(audio_storage().open(rec.stream_key, "rb"), content_type="audio/ogg")
    resp["Cache-Control"] = "private, no-store"
    return resp


# --- public community numbers -------------------------------------------------------


@api_view
def leaderboard(request: HttpRequest) -> dict[str, Any]:
    metric = request.GET.get("metric", "recordings")
    period = request.GET.get("period", "all")
    rows = svc.leaderboard(metric, period)
    you = None
    if request.user.is_authenticated and hasattr(request.user, "member"):
        name = request.user.member.display_name  # type: ignore[union-attr]
        you = next((r for r in rows if r["display_name"] == name), None)
    return {"metric": metric, "period": period, "rows": rows, "you": you}


@api_view
def totals(request: HttpRequest) -> dict[str, Any]:
    """Project-wide totals, shown only past a minimum size (ADR 0008)."""
    cfg = settings.NEXSE
    pub = public_recordings()
    contributors = Contributor.objects.filter(recordings__status=Recording.Status.APPROVED).distinct().count()
    if not cfg["AGGREGATE_COUNTERS_ENABLED"] or contributors < cfg["AGGREGATE_MIN_CONTRIBUTORS"]:
        return {"available": False}
    ms = pub.aggregate(ms=Sum("duration_ms"))["ms"] or 0
    return {
        "available": True,
        "recordings": pub.count(),
        "hours": round(ms / 3_600_000, 1),
        "speakers": contributors,
        "places": District.objects.filter(is_public=True).count()
        + Province.objects.filter(is_public=True).count(),
        "reviews": Review.objects.count(),
        "members": Member.objects.count(),
    }
