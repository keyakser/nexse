"""Prompts for a recording session (public, read-only)."""

from __future__ import annotations

import random

from django.http import HttpRequest

from nexse.core.api import ApiError, api_view
from nexse.prompts.models import Prompt, PromptSet

DEFAULT_SESSION = 30
MAX_SESSION = 40


def prompt_json(p: Prompt) -> dict[str, object]:
    picture = p.picture or (p.concept.picture if p.concept else None)
    return {
        "id": p.id,
        "code": p.code,
        "type": p.type,
        "text": p.text,
        "meaning": p.meaning_texts,
        "situation": p.situation_texts,
        "reader_notes": p.reader_notes,
        "concept": p.concept.code if p.concept else None,
        "concept_description": p.concept.descriptions if p.concept else {},
        "picture": picture.file.url if picture else None,
        "picture_alt": picture.alt_texts if picture else {},
        "min_duration_ms": p.min_duration_ms,
        "max_duration_ms": p.max_duration_ms,
    }


@api_view
def session(request: HttpRequest) -> dict[str, object]:
    variety = request.GET.get("variety", "")
    pset = (
        PromptSet.objects.filter(
            variety__code=variety, variety__is_active=True, status=PromptSet.Status.ACTIVE
        )
        .order_by("-imported_at")
        .first()
    )
    if pset is None:
        raise ApiError("no active prompt set for this variety", 404, "not_found")
    try:
        n = max(1, min(MAX_SESSION, int(request.GET.get("n", DEFAULT_SESSION))))
    except ValueError:
        n = DEFAULT_SESSION
    prompts = list(pset.prompts.select_related("concept__picture", "picture"))
    reads = [p for p in prompts if p.type == Prompt.Type.READ]
    elicits = [p for p in prompts if p.type == Prompt.Type.ELICIT]
    rng = random.SystemRandom()
    rng.shuffle(reads)
    rng.shuffle(elicits)
    # Alternate read and elicit prompts as long as both are available.
    chosen: list[Prompt] = []
    while len(chosen) < n and (reads or elicits):
        for pool in (reads, elicits):
            if pool and len(chosen) < n:
                chosen.append(pool.pop())
    return {
        "prompt_set": f"{pset.variety.code} {pset.version}",
        "prompts": [prompt_json(p) for p in chosen],
        "topics": [{"code": t.code, "texts": t.texts} for t in pset.topics.all()],
    }
