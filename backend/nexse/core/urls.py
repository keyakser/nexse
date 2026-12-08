from django.conf import settings
from django.http import HttpRequest, JsonResponse
from django.urls import path

from nexse.core.api import ApiError, api_view, csrf
from nexse.core.models import ConsentVersion, Variety

PLACEHOLDER = "[TRANSLATION_NEEDED]"


def health(request: HttpRequest) -> JsonResponse:
    return JsonResponse({"status": "ok"})


def public_config(request: HttpRequest) -> JsonResponse:
    """Non-secret configuration the frontend needs."""
    cfg = settings.NEXSE
    return JsonResponse(
        {
            "operator_name": cfg["OPERATOR_NAME"],
            "contact_email": cfg["CONTACT_EMAIL"],
            "dataset_license": cfg["DATASET_LICENSE"],
            "k_min_contributors": cfg["K_MIN_CONTRIBUTORS"],
            "repository_url": cfg["REPOSITORY_URL"],
            "languages": [
                {"code": c, "name": n, "rtl": c in settings.LANGUAGES_BIDI} for c, n in settings.LANGUAGES
            ],
            "varieties": [
                {
                    "code": v.code,
                    "names": v.names,
                    "script": v.script,
                    "direction": v.direction,
                    "active": v.is_active,
                }
                for v in Variety.objects.all()
            ],
        }
    )


@api_view
def consent(request: HttpRequest) -> dict[str, object]:
    """The current consent text in the requested language.

    If that language has no reviewed translation yet, the English text is
    returned with ``fallback: true`` and the UI says so. The language actually
    shown is what the contributor's consent is recorded under.
    """
    cv = ConsentVersion.objects.filter(is_current=True).first()
    if cv is None:
        raise ApiError("no consent text configured", 503, "unavailable")
    lang = request.GET.get("lang", "en")
    text = cv.texts.get(lang, "")
    fallback = not text or PLACEHOLDER in text
    shown = "en" if fallback else lang
    cfg = settings.NEXSE
    body = cv.texts.get(shown, "").format(
        k=cfg["K_MIN_CONTRIBUTORS"],
        license=cfg["DATASET_LICENSE"],
        operator=cfg["OPERATOR_NAME"],
        contact=cfg["CONTACT_EMAIL"],
    )
    return {"version": cv.version, "language": shown, "fallback": fallback, "text": body}


urlpatterns = [
    path("health", health),
    path("csrf", csrf),
    path("consent", consent),
    path("config", public_config),
]
