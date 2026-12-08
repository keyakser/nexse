from django.conf import settings
from django.http import HttpRequest, JsonResponse
from django.urls import path

from nexse.core.models import Variety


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


urlpatterns = [
    path("health", health),
    path("config", public_config),
]
