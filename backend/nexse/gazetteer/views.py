"""Read-only gazetteer API for the province/district picker.

Search matches official and Kurdish names, accent- and script-insensitively
(see nexse.lib.textfold). Superseded units are not offered for new
contributions but stay in the database.
"""

from __future__ import annotations

from django.db.models import Prefetch, QuerySet
from django.http import HttpRequest, JsonResponse
from django.shortcuts import get_object_or_404

from nexse.gazetteer.models import AdminUnit, Country, District, NameStatus, PlaceName, Province
from nexse.gazetteer.names import localized
from nexse.lib.textfold import fold

MAX_RESULTS = 100


def _names(unit: AdminUnit) -> list[dict[str, str]]:
    return [
        {"variety": n.variety.code, "script": n.script, "name": n.name, "source": n.source}
        for n in unit.names.all()  # type: ignore[attr-defined]
    ]


def _unit(unit: AdminUnit) -> dict[str, object]:
    return {
        "id": unit.id,
        "official_name": unit.official_name,
        "official_name_latin": unit.official_name_latin,
        "kurdish_names": _names(unit),
        "names": localized(unit.display_names, _names(unit)),
        "focus": unit.is_focus,
    }


_ACCEPTED = Prefetch(
    "names",
    queryset=PlaceName.objects.filter(status=NameStatus.ACCEPTED).select_related("variety"),
)


def _search(qs: QuerySet, q: str) -> QuerySet:  # type: ignore[type-arg]
    for term in fold(q).split():
        qs = qs.filter(search_text__contains=term)
    return qs


def countries(request: HttpRequest) -> JsonResponse:
    data = [
        {
            "code": c.code,
            "names": c.names,
            "level1_terms": c.level1_terms,
            "level2_terms": c.level2_terms,
        }
        for c in Country.objects.filter(is_active=True)
    ]
    return JsonResponse({"results": data})


def provinces(request: HttpRequest, country: str) -> JsonResponse:
    get_object_or_404(Country, code=country.upper(), is_active=True)
    qs = Province.objects.filter(country_id=country.upper(), superseded_in__isnull=True)
    qs = _search(qs, request.GET.get("q", "")).prefetch_related(_ACCEPTED)
    qs = qs.order_by("-is_focus", "official_name_latin")[:MAX_RESULTS]
    return JsonResponse({"results": [_unit(p) for p in qs]})


def districts(request: HttpRequest, province: str) -> JsonResponse:
    get_object_or_404(Province, id=province)
    qs = District.objects.filter(province_id=province, superseded_in__isnull=True)
    qs = _search(qs, request.GET.get("q", "")).prefetch_related(_ACCEPTED)
    qs = qs.order_by("-is_focus", "official_name_latin")[:MAX_RESULTS]
    return JsonResponse({"results": [_unit(d) for d in qs]})
