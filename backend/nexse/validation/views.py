"""Server-rendered pages for validators, linguists and moderators.

Plain Django templates and forms, no JavaScript needed. Reviewers see the
variety, place (district at most), prompt and written form, never the
contributor's pseudonym, locality note, age or gender.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import wraps
from typing import Any

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q
from django.http import FileResponse, Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from nexse.contributions import services as contrib
from nexse.contributions.models import Recording
from nexse.prompts.models import Prompt, PromptSet
from nexse.validation import services as svc
from nexse.validation.models import Flag, Transcript, VariantGroup, VariationTag, VariationType


def role_required(*roles: str) -> Callable[..., Any]:
    def deco(view: Callable[..., HttpResponse]) -> Callable[..., HttpResponse]:
        @login_required
        @wraps(view)
        def wrapper(request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
            if not any(svc.has_role(request.user, r) for r in roles):
                raise PermissionDenied
            return view(request, *args, **kwargs)

        return wrapper

    return deco


ANY_ROLE = (svc.VALIDATOR, svc.LINGUIST, svc.MODERATOR)


def _roles(user: Any) -> dict[str, bool]:
    return {r: svc.has_role(user, r) for r in ANY_ROLE}


@role_required(*ANY_ROLE)
def dashboard(request: HttpRequest) -> HttpResponse:
    ctx = {
        "roles": _roles(request.user),
        "queue": svc.queue_for(request.user).count(),
        "open_flags": Flag.objects.filter(status=Flag.Status.OPEN).count(),
        "approved": Recording.objects.filter(status=Recording.Status.APPROVED).count(),
    }
    return render(request, "validation/dashboard.html", ctx)


def _detail_ctx(rec: Recording) -> dict[str, Any]:
    return {
        "rec": rec,
        "transcripts": svc.current_transcripts(rec),
        "history": rec.transcripts.select_related("author").order_by("kind", "language", "-version"),
        "tags": svc.active_tags(rec),
        "tag_types": VariationType.choices,
        "text_kinds": Transcript.Kind.choices,
        "flag_reasons": Flag.Reason.choices,
        "reject_reasons": svc.REJECT_REASONS.items(),
    }


@role_required(svc.VALIDATOR, svc.LINGUIST)
def review_next(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        rec = get_object_or_404(Recording, pk=request.POST.get("recording"))
        try:
            if text := request.POST.get("transcript", "").strip():
                svc.add_transcript(rec, request.user, Transcript.Kind.TRANSCRIPT, "", text)
            for t in request.POST.getlist("tags"):
                svc.add_tag(rec, request.user, t)
            if reason := request.POST.get("flag"):
                svc.raise_flag(rec, request.user, reason, request.POST.get("flag_note", ""))
            status = svc.review(
                rec, request.user, request.POST.get("decision", ""), request.POST.getlist("reasons")
            )
            messages.success(request, f"Saved. Recording is now {status}.")
        except svc.ReviewError as e:
            messages.error(request, str(e))
        return redirect("validation:review")
    rec = svc.next_for_review(request.user)
    ctx = _detail_ctx(rec) if rec else {"rec": None}
    ctx["remaining"] = svc.queue_for(request.user).count()
    return render(request, "validation/review.html", ctx)


@role_required(*ANY_ROLE)
def recording_detail(request: HttpRequest, pk: str) -> HttpResponse:
    rec = get_object_or_404(
        Recording.objects.select_related("prompt", "contributor__province", "contributor__district"), pk=pk
    )
    if rec.kind == Recording.Kind.SPOKEN_CONSENT and not svc.has_role(request.user, svc.MODERATOR):
        raise PermissionDenied
    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "transcript":
                svc.add_transcript(
                    rec,
                    request.user,
                    request.POST.get("kind", ""),
                    request.POST.get("language", ""),
                    request.POST.get("text", ""),
                )
            elif action == "tag":
                svc.add_tag(rec, request.user, request.POST.get("type", ""), request.POST.get("note", ""))
            elif action == "retract":
                svc.retract_tag(
                    get_object_or_404(VariationTag, pk=request.POST.get("tag"), recording=rec), request.user
                )
            elif action == "flag":
                svc.raise_flag(
                    rec, request.user, request.POST.get("reason", ""), request.POST.get("note", "")
                )
            else:
                raise svc.ReviewError("unknown action")
            messages.success(request, "Saved.")
        except svc.ReviewError as e:
            messages.error(request, str(e))
        return redirect("validation:recording", pk=rec.pk)
    ctx = _detail_ctx(rec)
    ctx["roles"] = _roles(request.user)
    return render(request, "validation/recording.html", ctx)


@role_required(*ANY_ROLE)
def audio(request: HttpRequest, pk: str) -> FileResponse:
    rec = get_object_or_404(Recording, pk=pk)
    if rec.kind == Recording.Kind.SPOKEN_CONSENT and not svc.has_role(request.user, svc.MODERATOR):
        raise PermissionDenied
    if not rec.stream_key:
        raise Http404
    resp = FileResponse(contrib.audio_storage().open(rec.stream_key, "rb"), content_type="audio/ogg")
    resp["Cache-Control"] = "private, no-store"
    return resp


@role_required(svc.LINGUIST)
def variants_index(request: HttpRequest) -> HttpResponse:
    prompts = (
        Prompt.objects.filter(prompt_set__status=PromptSet.Status.ACTIVE)
        .select_related("prompt_set__variety")
        .annotate(
            approved=Count("recording", filter=Q(recording__status=Recording.Status.APPROVED)),
            ungrouped=Count(
                "recording",
                filter=Q(recording__status=Recording.Status.APPROVED, recording__variant_group__isnull=True),
            ),
        )
        .order_by("prompt_set__variety", "position")
    )
    return render(request, "validation/variants_index.html", {"prompts": prompts})


@role_required(svc.LINGUIST)
def variants_prompt(request: HttpRequest, prompt_id: int) -> HttpResponse:
    prompt = get_object_or_404(Prompt, pk=prompt_id)
    if request.method == "POST":
        ids = request.POST.getlist("recordings")
        try:
            if not ids:
                raise svc.ReviewError("select at least one recording")
            if label := request.POST.get("new_label", "").strip():
                group: VariantGroup | None = svc.create_group(
                    prompt.id, label, request.POST.get("new_form", ""), request.user
                )
            elif request.POST.get("group") == "none":
                group = None
            else:
                group = get_object_or_404(VariantGroup, pk=request.POST.get("group"), prompt=prompt)
            n = svc.assign_group(ids, group, request.user)
            messages.success(request, f"{n} recordings updated.")
        except svc.ReviewError as e:
            messages.error(request, str(e))
        return redirect("validation:variants_prompt", prompt_id=prompt.id)
    ctx = {
        "prompt": prompt,
        "buckets": svc.forms_for_prompt(prompt.id),
        "groups": VariantGroup.objects.filter(prompt=prompt)
        .annotate(n=Count("recordings"))
        .order_by("label"),
    }
    return render(request, "validation/variants_prompt.html", ctx)


@role_required(svc.MODERATOR)
def flags(request: HttpRequest) -> HttpResponse:
    items = (
        Flag.objects.filter(status=Flag.Status.OPEN)
        .select_related("recording__prompt")
        .order_by("created_at")
    )
    return render(request, "validation/flags.html", {"flags": items})


@require_POST
@role_required(svc.MODERATOR)
def resolve_flag(request: HttpRequest, pk: int) -> HttpResponse:
    flag = get_object_or_404(Flag, pk=pk, status=Flag.Status.OPEN)
    try:
        svc.resolve_flag(flag, request.user, request.POST.get("action", ""))
        messages.success(request, "Flag resolved.")
    except svc.ReviewError as e:
        messages.error(request, str(e))
    return redirect("validation:flags")
