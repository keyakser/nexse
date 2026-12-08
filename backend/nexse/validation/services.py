"""Review workflow, text layers, tags, flags and variant grouping.

Approval rule (settings.NEXSE["REQUIRED_APPROVALS"], default 2):
* that many approvals  -> approved (and the k-anonymity cache is refreshed)
* that many rejections -> rejected
* otherwise (e.g. one each) the recording stays in the queue for another
  independent reviewer.
Reviewers never see each other's decisions before deciding.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Count, Max, Q, QuerySet
from django.utils import timezone

from nexse.contributions import disclosure
from nexse.contributions.models import Recording
from nexse.core.models import AuditLog
from nexse.lib.scripts import detect_script
from nexse.validation.models import Flag, Review, Transcript, VariantGroup, VariationTag, VariationType

VALIDATOR, LINGUIST, MODERATOR = "validator", "linguist", "moderator"
REVIEW_ROLES = ("validator", "linguist", "moderator")
REVIEWABLE_KINDS = (Recording.Kind.PROMPT, Recording.Kind.FREE_SPEECH)
REJECT_REASONS = {
    "audio_quality": "Audio quality too poor",
    "prompt_mismatch": "Does not match the prompt",
    "personal_info": "Contains personal information",
    "label_implausible": "Variety or place label implausible",
    "not_speech": "No speech / not this language",
}


class ReviewError(ValueError):
    pass


def has_role(user: Any, role: str) -> bool:
    if not user.is_authenticated:
        return False
    return bool(user.is_superuser or user.groups.filter(name=role).exists())


def required() -> int:
    return int(settings.NEXSE["REQUIRED_APPROVALS"])


def audit(user: Any, action: str, obj: Any, **details: Any) -> None:
    """Record a moderation/linguist action. ``details`` must hold ids only."""
    AuditLog.objects.create(
        actor=user,
        action=action,
        object_type=type(obj).__name__.lower() if obj is not None else "",
        object_id=str(obj.pk) if obj is not None else "",
        details=details,
    )


# --- review queue -------------------------------------------------------------


def queue_for(user: Any) -> QuerySet[Recording]:
    return (
        Recording.objects.filter(status=Recording.Status.PENDING, kind__in=REVIEWABLE_KINDS)
        .exclude(stream_key="")
        .exclude(reviews__reviewer=user)
        .order_by("created_at")
    )


def next_for_review(user: Any) -> Recording | None:
    return queue_for(user).select_related("prompt", "contributor__province", "contributor__district").first()


@transaction.atomic
def review(recording: Recording, user: Any, decision: str, reasons: list[str] | None = None) -> str:
    rec = Recording.objects.select_for_update().get(pk=recording.pk)
    if rec.status != Recording.Status.PENDING:
        raise ReviewError("this recording is no longer pending")
    if decision not in Review.Decision.values:
        raise ReviewError("unknown decision")
    reasons = [r for r in (reasons or []) if r in REJECT_REASONS]
    if decision == Review.Decision.REJECT and not reasons:
        raise ReviewError("choose at least one reason for rejecting")
    try:
        with transaction.atomic():
            Review.objects.create(recording=rec, reviewer=user, decision=decision, reasons=reasons)
    except IntegrityError as e:
        raise ReviewError("you have already reviewed this recording") from e
    counts = rec.reviews.aggregate(
        yes=Count("id", filter=Q(decision=Review.Decision.APPROVE)),
        no=Count("id", filter=Q(decision=Review.Decision.REJECT)),
    )
    if counts["yes"] >= required():
        rec.status = Recording.Status.APPROVED
        rec.approved_at = timezone.now()
        rec.save(update_fields=["status", "approved_at"])
        transaction.on_commit(disclosure.recompute)
    elif counts["no"] >= required():
        rec.status = Recording.Status.REJECTED
        rec.save(update_fields=["status"])
    return rec.status


# --- text layers and tags -----------------------------------------------------


def role_of(user: Any) -> str:
    return LINGUIST if has_role(user, LINGUIST) else VALIDATOR


@transaction.atomic
def add_transcript(recording: Recording, user: Any, kind: str, language: str, text: str) -> Transcript:
    if kind not in Transcript.Kind.values:
        raise ReviewError("unknown text layer")
    text = text.strip()
    if not text or len(text) > 2000:
        raise ReviewError("text must be 1-2000 characters")
    language = language.strip()[:8] or recording.contributor.variety.code
    last = recording.transcripts.filter(kind=kind, language=language).aggregate(v=Max("version"))["v"] or 0
    return Transcript.objects.create(
        recording=recording,
        kind=kind,
        language=language,
        script=detect_script(text),
        text=text,
        author=user,
        author_role=role_of(user),
        version=last + 1,
    )


def current_transcripts(recording: Recording) -> list[Transcript]:
    """Latest version per (kind, language)."""
    seen: set[tuple[str, str]] = set()
    out = []
    for t in recording.transcripts.order_by("kind", "language", "-version"):
        if (t.kind, t.language) not in seen:
            seen.add((t.kind, t.language))
            out.append(t)
    return out


def add_tag(recording: Recording, user: Any, type_: str, note: str = "") -> VariationTag:
    if type_ not in VariationType.values:
        raise ReviewError("unknown variation type")
    return VariationTag.objects.create(recording=recording, type=type_, note=note.strip()[:500], author=user)


def retract_tag(tag: VariationTag, user: Any) -> VariationTag:
    """Append-only: retraction is a new row that supersedes the old one."""
    tag.is_retracted = True
    tag.save(update_fields=["is_retracted"])
    return VariationTag.objects.create(
        recording=tag.recording,
        type=tag.type,
        note=tag.note,
        author=user,
        version=tag.version + 1,
        supersedes=tag,
        is_retracted=True,
    )


def active_tags(recording: Recording) -> QuerySet[VariationTag]:
    return recording.variation_tags.filter(is_retracted=False)


# --- flags (moderators) -------------------------------------------------------


def raise_flag(recording: Recording, user: Any, reason: str, note: str = "") -> Flag:
    if reason not in Flag.Reason.values:
        raise ReviewError("unknown flag reason")
    return Flag.objects.create(recording=recording, raised_by=user, reason=reason, note=note[:500])


@transaction.atomic
def resolve_flag(flag: Flag, user: Any, action: str) -> None:
    """action: dismiss | hide_recording | hide_written_form."""
    rec = flag.recording
    if action == "hide_recording":
        was_approved = rec.status == Recording.Status.APPROVED
        rec.status = Recording.Status.HIDDEN
        rec.save(update_fields=["status"])
        if was_approved:
            transaction.on_commit(disclosure.recompute)
    elif action == "hide_written_form":
        rec.local_written_form_flagged = True
        rec.save(update_fields=["local_written_form_flagged"])
    elif action != "dismiss":
        raise ReviewError("unknown action")
    flag.status = Flag.Status.RESOLVED
    flag.resolved_by = user
    flag.save(update_fields=["status", "resolved_by"])
    audit(user, f"flag.{action}", flag, recording=str(rec.pk), reason=flag.reason)


# --- variant grouping (linguists) ---------------------------------------------


def forms_for_prompt(prompt_id: int) -> list[dict[str, Any]]:
    """Approved recordings of a prompt, bucketed by exact folded written form.

    Buckets are only *suggestions* (exact match after folding); a linguist
    decides which group each recording belongs to.
    """
    recs = (
        Recording.objects.filter(
            prompt_id=prompt_id, status=Recording.Status.APPROVED, local_written_form_flagged=False
        )
        .select_related("variant_group", "contributor__province", "contributor__district")
        .order_by("local_written_form_folded", "created_at")
    )
    buckets: dict[str, list[Recording]] = defaultdict(list)
    for r in recs:
        buckets[r.local_written_form_folded].append(r)
    return [
        {"fold_key": k, "forms": sorted({r.local_written_form for r in v}), "recordings": v}
        for k, v in sorted(buckets.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    ]


@transaction.atomic
def assign_group(recording_ids: list[str], group: VariantGroup | None, user: Any) -> int:
    n = Recording.objects.filter(id__in=recording_ids, status=Recording.Status.APPROVED).update(
        variant_group=group
    )
    audit(user, "variant.assign", group, recordings=len(recording_ids))
    return n


def create_group(prompt_id: int, label: str, representative_form: str, user: Any) -> VariantGroup:
    label = label.strip()[:200]
    if not label:
        raise ReviewError("a group needs a label")
    g = VariantGroup.objects.create(
        prompt_id=prompt_id,
        label=label,
        representative_form=representative_form.strip()[:200],
        created_by=user,
    )
    audit(user, "variant.create", g)
    return g
