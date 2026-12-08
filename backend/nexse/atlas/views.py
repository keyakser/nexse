"""Public map API. Everything here is filtered by consent and k-anonymity.

Rules applied on every response:
* only approved recordings (never pending, rejected, hidden, spoken consent);
* a district is shown only if it has >= K approved contributors; otherwise
  its contributors appear as "somewhere in <province>" if the province has
  >= K; otherwise not at all;
* counts are only revealed for public units (never a number below K);
* no pseudonym, age, gender, locality note or own speech label is exposed;
* written forms hidden by a moderator are omitted.
"""

from __future__ import annotations

import json
import random
from collections import Counter, defaultdict
from typing import Any

from django.conf import settings
from django.contrib.gis.db.models.aggregates import Union
from django.core.cache import cache
from django.db.models import Count, Q, QuerySet
from django.http import FileResponse, Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404

from nexse.contributions import disclosure
from nexse.contributions.models import Recording
from nexse.contributions.services import audio_storage
from nexse.core.api import ApiError, api_view
from nexse.gazetteer.models import AdminUnit, District, NameStatus, PlaceName, Province
from nexse.gazetteer.names import localized, unit_names
from nexse.lib.textfold import fold
from nexse.prompts.models import Prompt, PromptSet
from nexse.validation.models import Transcript, VariationTag

PUBLIC_KINDS = (Recording.Kind.PROMPT, Recording.Kind.FREE_SPEECH)
PROVINCE_TOLERANCE = 0.01  # degrees; simplification for display only
DISTRICT_TOLERANCE = 0.003


def public_recordings() -> QuerySet[Recording]:
    """Approved recordings whose contributor is placed at district or province level."""
    return Recording.objects.filter(status=Recording.Status.APPROVED, kind__in=PUBLIC_KINDS).filter(
        Q(contributor__district__is_public=True) | Q(contributor__province__is_public=True)
    )


def at_district(district_id: str) -> QuerySet[Recording]:
    return public_recordings().filter(
        contributor__district_id=district_id, contributor__district__is_public=True
    )


def at_province_aggregate(province_id: str) -> QuerySet[Recording]:
    """Contributors of a public province who cannot be shown at district level."""
    return public_recordings().filter(
        Q(contributor__district__isnull=True) | Q(contributor__district__is_public=False),
        contributor__province_id=province_id,
        contributor__province__is_public=True,
    )


def _cached(key: str, ttl: int, build: Any) -> Any:
    full = f"atlas:{disclosure.version()}:{key}"
    data = cache.get(full)
    if data is None:
        data = build()
        cache.set(full, data, ttl)
    return data


def _json(data: Any, max_age: int = 60) -> HttpResponse:
    resp = HttpResponse(data if isinstance(data, str) else json.dumps(data), content_type="application/json")
    resp["Cache-Control"] = f"public, max-age={max_age}"
    return resp


def _names(unit: AdminUnit, names: dict[str, list[dict[str, str]]]) -> dict[str, Any]:
    return {
        "id": unit.id,
        "name": unit.official_name or unit.official_name_latin,
        "name_latin": unit.official_name_latin or unit.official_name,
        "kurdish_names": names.get(unit.id, []),
        "names": localized(unit.display_names, names.get(unit.id, [])),
    }


def _accepted_names(ids: list[str]) -> dict[str, list[dict[str, str]]]:
    out: dict[str, list[dict[str, str]]] = defaultdict(list)
    q = PlaceName.objects.filter(status=NameStatus.ACCEPTED).filter(
        Q(province_id__in=ids) | Q(district_id__in=ids)
    )
    for n in q.select_related("variety"):
        out[n.province_id or n.district_id].append(
            {"variety": n.variety.code, "script": n.script, "name": n.name, "source": n.source}
        )
    return out


def _feature(unit: AdminUnit, tolerance: float, props: dict[str, Any]) -> dict[str, Any]:
    geom = unit.geom_web.simplify(tolerance, preserve_topology=True)
    return {"type": "Feature", "id": unit.id, "geometry": json.loads(geom.geojson), "properties": props}


def _round(obj: Any) -> Any:
    if isinstance(obj, float):
        return round(obj, 4)
    if isinstance(obj, list):
        return [_round(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _round(v) for k, v in obj.items()}
    return obj


def provinces(request: HttpRequest) -> HttpResponse:
    def build() -> str:
        qs = list(Province.objects.filter(superseded_in__isnull=True, country__is_active=True))
        names = _accepted_names([p.id for p in qs])
        feats = []
        for p in qs:
            props = _names(p, names) | {
                "country": p.country_id,
                "public": p.is_public,
                "contributors": p.approved_contributor_count if p.is_public else 0,
                "focus": p.is_focus,
                "centroid": [p.centroid.x, p.centroid.y],
            }
            feats.append(_feature(p, PROVINCE_TOLERANCE, props))
        return json.dumps(_round({"type": "FeatureCollection", "features": feats}))

    return _json(_cached("provinces", 3600, build), 300)


def districts(request: HttpRequest, province: str) -> HttpResponse:
    get_object_or_404(Province, id=province)

    def build() -> str:
        qs = list(District.objects.filter(province_id=province, superseded_in__isnull=True))
        names = _accepted_names([d.id for d in qs])
        feats = []
        for d in qs:
            props = _names(d, names) | {
                "province": province,
                "public": d.is_public,
                "contributors": d.approved_contributor_count if d.is_public else 0,
                "centroid": [d.centroid.x, d.centroid.y],
            }
            feats.append(_feature(d, DISTRICT_TOLERANCE, props))
        return json.dumps(_round({"type": "FeatureCollection", "features": feats}))

    return _json(_cached(f"districts:{province}", 3600, build), 300)


def kri(request: HttpRequest) -> HttpResponse:
    def build() -> str:
        geom = Province.objects.filter(id__in=settings.NEXSE["KRI_PROVINCES"]).aggregate(g=Union("geom_web"))[
            "g"
        ]
        feats = []
        if geom is not None:
            simple = geom.simplify(PROVINCE_TOLERANCE, preserve_topology=True)
            feats.append(
                {"type": "Feature", "id": "kri", "geometry": json.loads(simple.geojson), "properties": {}}
            )
        return json.dumps(_round({"type": "FeatureCollection", "features": feats}))

    return _json(_cached("kri", 86400, build), 3600)


# --- recordings ---------------------------------------------------------------


def _prompt(p: Prompt) -> dict[str, Any]:
    return {
        "id": p.id,
        "code": p.code,
        "type": p.type,
        "text": p.text,
        "meaning": p.meaning_texts,
        "concept_description": p.concept.descriptions if p.concept else {},
    }


def _serialize(recs: QuerySet[Recording]) -> list[dict[str, Any]]:
    recs = recs.select_related("variant_group", "contributor__district", "contributor__province").order_by(
        "prompt__position", "created_at"
    )
    rec_list = list(recs)
    ids = [r.id for r in rec_list]
    texts: dict[Any, dict[str, str]] = defaultdict(dict)
    for t in Transcript.objects.filter(recording_id__in=ids).order_by(
        "recording", "kind", "language", "version"
    ):
        texts[t.recording_id][t.kind] = t.text  # later versions overwrite earlier ones
    tags: dict[Any, set[str]] = defaultdict(set)
    for rid, typ in VariationTag.objects.filter(recording_id__in=ids, is_retracted=False).values_list(
        "recording_id", "type"
    ):
        tags[rid].add(typ)
    out = []
    for r in rec_list:
        c = r.contributor
        level = "district" if c.district_id and c.district.is_public else "province"
        out.append(
            {
                "id": str(r.id),
                "kind": r.kind,
                "prompt": r.prompt_id,
                "topic": r.free_speech_topic,
                "audio": f"/api/v1/audio/{r.id}",
                "duration_ms": r.duration_ms,
                "local_alternative": r.is_local_alternative,
                "written_form": "" if r.local_written_form_flagged else r.local_written_form,
                "script": "" if r.local_written_form_flagged else r.local_written_script,
                "transcript": texts[r.id].get(Transcript.Kind.TRANSCRIPT, ""),
                "standard": texts[r.id].get(Transcript.Kind.STANDARD, ""),
                "gloss": texts[r.id].get(Transcript.Kind.GLOSS, ""),
                "tags": sorted(tags[r.id]),
                "variant_group": (
                    {
                        "id": r.variant_group_id,
                        "label": r.variant_group.label,
                        "form": r.variant_group.representative_form,
                    }
                    if r.variant_group
                    else None
                ),
                "level": level,
                "place": c.district_id if level == "district" else c.province_id,
            }
        )
    return out


def _filter(recs: QuerySet[Recording], request: HttpRequest) -> QuerySet[Recording]:
    if variety := request.GET.get("variety"):
        recs = recs.filter(contributor__variety__code=variety)
    if prompt := request.GET.get("prompt"):
        recs = recs.filter(prompt_id=int(prompt)) if prompt.isdigit() else recs.none()
    if tag := request.GET.get("tag"):
        recs = recs.filter(variation_tags__type=tag, variation_tags__is_retracted=False).distinct()
    return recs


@api_view
def unit(request: HttpRequest, unit_id: str) -> dict[str, Any]:
    """Recordings for a public district, or the aggregate of a public province."""
    d = District.objects.filter(id=unit_id).select_related("province").first()
    if d is not None:
        if not d.is_public:
            raise ApiError("not enough contributors here yet", 404, "not_public")
        recs = at_district(d.id)
        info = _names(d, _accepted_names([d.id])) | {
            "level": "district",
            "province": _names(d.province, _accepted_names([d.province_id])),
            "contributors": d.approved_contributor_count,
        }
    else:
        p = get_object_or_404(Province, id=unit_id)
        if not p.is_public:
            raise ApiError("not enough contributors here yet", 404, "not_public")
        recs = at_province_aggregate(p.id)
        public_districts = District.objects.filter(province=p, is_public=True)
        info = _names(p, _accepted_names([p.id])) | {
            "level": "province",
            "contributors": p.approved_contributor_count,
            "public_districts": [
                {
                    "id": x.id,
                    "name": x.official_name or x.official_name_latin,
                    "names": unit_names(x),
                    "contributors": x.approved_contributor_count,
                }
                for x in public_districts
            ],
        }
    data = _serialize(_filter(recs, request))
    prompts = Prompt.objects.filter(id__in={r["prompt"] for r in data if r["prompt"]}).select_related(
        "concept"
    )
    return {"unit": info, "prompts": [_prompt(p) for p in prompts.order_by("position")], "recordings": data}


@api_view
def prompts(request: HttpRequest) -> dict[str, Any]:
    qs = Prompt.objects.filter(prompt_set__status=PromptSet.Status.ACTIVE).select_related(
        "concept", "prompt_set__variety"
    )
    if variety := request.GET.get("variety"):
        qs = qs.filter(prompt_set__variety__code=variety)
    counts = dict(
        public_recordings().filter(prompt__in=qs).values_list("prompt_id").annotate(n=Count("id")).order_by()
    )
    return {
        "prompts": [
            _prompt(p) | {"variety": p.prompt_set.variety.code, "recordings": counts.get(p.id, 0)}
            for p in qs.order_by("prompt_set__variety", "position")
        ]
    }


@api_view
def wordmap(request: HttpRequest) -> dict[str, Any]:
    """For one prompt: which variant groups are heard in each public unit."""
    prompt = get_object_or_404(Prompt, id=request.GET.get("prompt") or 0)
    recs = _filter(public_recordings().filter(prompt=prompt), request).select_related(
        "variant_group", "contributor__district"
    )
    per_unit: dict[str, Counter[int | None]] = defaultdict(Counter)
    groups: dict[int, dict[str, Any]] = {}
    for r in recs:
        c = r.contributor
        place = c.district_id if c.district_id and c.district.is_public else c.province_id
        per_unit[place][r.variant_group_id] += 1
        if r.variant_group_id and r.variant_group_id not in groups:
            groups[r.variant_group_id] = {
                "id": r.variant_group_id,
                "label": r.variant_group.label,
                "form": r.variant_group.representative_form,
            }
    units = [
        {
            "unit": u,
            "groups": [{"group": g, "recordings": n} for g, n in c.most_common()],
            "dominant": next((g for g, _ in c.most_common() if g is not None), None),
        }
        for u, c in per_unit.items()
    ]
    return {"prompt": _prompt(prompt), "groups": list(groups.values()), "units": units}


@api_view
def spellings(request: HttpRequest) -> dict[str, Any]:
    """All written forms contributors gave for one prompt, with counts."""
    prompt = get_object_or_404(Prompt, id=request.GET.get("prompt") or 0)
    recs = _filter(
        public_recordings().filter(prompt=prompt, local_written_form_flagged=False), request
    ).exclude(local_written_form="")
    rows = (
        recs.values("local_written_form", "local_written_script", "variant_group_id", "variant_group__label")
        .annotate(n=Count("id"))
        .order_by("-n", "local_written_form")
    )
    return {
        "prompt": _prompt(prompt),
        "forms": [
            {
                "form": r["local_written_form"],
                "script": r["local_written_script"],
                "group": r["variant_group_id"],
                "group_label": r["variant_group__label"],
                "recordings": r["n"],
            }
            for r in rows
        ],
    }


@api_view
def search(request: HttpRequest) -> dict[str, Any]:
    """Search places, prompts and written forms/transcripts (accent- and script-insensitive)."""
    q = fold(request.GET.get("q", ""))
    if len(q) < 2:
        return {"places": [], "prompts": [], "forms": []}
    terms = q.split()
    places = Province.objects.filter(superseded_in__isnull=True)
    dists = District.objects.filter(superseded_in__isnull=True)
    for t in terms:
        places = places.filter(search_text__contains=t)
        dists = dists.filter(search_text__contains=t)
    place_hits = [
        {
            "id": p.id,
            "name": p.official_name or p.official_name_latin,
            "names": unit_names(p),
            "level": "province",
            "public": p.is_public,
        }
        for p in places[:10]
    ] + [
        {
            "id": d.id,
            "name": d.official_name or d.official_name_latin,
            "names": unit_names(d),
            "level": "district",
            "public": d.is_public,
            "province": d.province_id,
        }
        for d in dists[:20]
    ]
    pub = public_recordings()
    forms = pub.filter(local_written_form_flagged=False)
    tr_ids = Transcript.objects.filter(text_folded__contains=q).values("recording_id")
    form_hits = (
        forms.filter(Q(local_written_form_folded__contains=q) | Q(id__in=tr_ids))
        .values("prompt_id", "local_written_form")
        .annotate(n=Count("id"))
        .order_by("-n")[:30]
    )
    prompt_hits = Prompt.objects.filter(prompt_set__status=PromptSet.Status.ACTIVE).filter(
        Q(code__icontains=q) | Q(text__icontains=request.GET.get("q", ""))
    )[:10]
    return {
        "places": place_hits,
        "prompts": [{"id": p.id, "code": p.code, "text": p.text} for p in prompt_hits],
        "forms": [
            {"prompt": f["prompt_id"], "form": f["local_written_form"], "recordings": f["n"]}
            for f in form_hits
        ],
    }


@api_view
def random_unit(request: HttpRequest) -> dict[str, Any]:
    ids = list(District.objects.filter(is_public=True).values_list("id", flat=True))
    ids += list(Province.objects.filter(is_public=True).values_list("id", flat=True))
    if not ids:
        raise ApiError("no public places yet", 404, "not_found")
    return {"unit": random.SystemRandom().choice(ids)}


@api_view
def highlight(request: HttpRequest) -> dict[str, Any]:
    """Landing-page sample: one prompt heard in up to three different public places.

    Uses only what the map already exposes (approved, k-anonymous, place-level).
    """

    def build() -> dict[str, Any]:
        recs = list(
            public_recordings()
            .filter(kind=Recording.Kind.PROMPT, prompt__isnull=False)
            .select_related("prompt__concept", "contributor__district", "contributor__province")
            .order_by("prompt__position", "approved_at")
        )
        by_prompt: dict[int, dict[str, Recording]] = defaultdict(dict)
        for r in recs:
            c = r.contributor
            unit = c.district if c.district_id and c.district.is_public else c.province
            by_prompt[r.prompt_id].setdefault(unit.id, r)
        if not by_prompt:
            return {"prompt": None, "recordings": []}
        pid = max(by_prompt, key=lambda k: len(by_prompt[k]))
        chosen = list(by_prompt[pid].items())[:3]
        out = []
        for unit_id, r in chosen:
            c = r.contributor
            d = c.district if c.district_id and c.district.is_public else None
            out.append(
                {
                    "id": str(r.id),
                    "audio": f"/api/v1/audio/{r.id}",
                    "unit": unit_id,
                    "place": (d.official_name or d.official_name_latin) if d else "",
                    "place_names": unit_names(d) if d else {},
                    "province": c.province.official_name or c.province.official_name_latin,
                    "province_names": unit_names(c.province),
                    "duration_ms": r.duration_ms,
                }
            )
        return {"prompt": _prompt(chosen[0][1].prompt), "recordings": out}

    return _cached("highlight", 600, build)


@api_view
def stats(request: HttpRequest) -> dict[str, Any]:
    out: dict[str, Any] = {
        "k": disclosure.k(),
        "kri_provinces": settings.NEXSE["KRI_PROVINCES"],
        "basemap_style_url": settings.NEXSE["BASEMAP_STYLE_URL"],
    }
    if settings.NEXSE["AGGREGATE_COUNTERS_ENABLED"]:
        out["recordings"] = public_recordings().count()
        out["public_districts"] = District.objects.filter(is_public=True).count()
    return out


def audio(request: HttpRequest, pk: str) -> FileResponse:
    """Stream a public recording (Opus). 404 for anything not public."""
    try:
        rec = public_recordings().get(pk=pk)
    except Recording.DoesNotExist as e:
        raise Http404 from e
    if not rec.stream_key:
        raise Http404
    resp = FileResponse(audio_storage().open(rec.stream_key, "rb"), content_type="audio/ogg")
    resp["Cache-Control"] = "public, max-age=3600"
    return resp
