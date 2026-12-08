"""Contributor API: create, upload (resumable), suggestions, withdraw."""

from __future__ import annotations

from django.http import HttpRequest
from django.views.decorators.http import require_http_methods, require_POST

from nexse.contributions import services
from nexse.contributions.models import UploadSession
from nexse.core import ratelimit
from nexse.core.api import ApiError, api_view, json_body


def _upload_key(request: HttpRequest) -> str:
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Upload "):
        raise ApiError("missing upload key", 401, "unauthorized")
    return auth[len("Upload ") :].strip()


def _contributor(request: HttpRequest):  # type: ignore[no-untyped-def]
    key = _upload_key(request)
    ratelimit.hit("upload", key, limit=600, window=3600)
    return services.contributor_from_upload_key(key)


@require_POST
@api_view
def create(request: HttpRequest) -> dict[str, str]:
    # No client address is available (by design): a global bucket stops floods.
    ratelimit.hit("create", "global", limit=120, window=60)
    contributor, upload_key, token = services.create_contributor(json_body(request))
    member = getattr(request.user, "member", None) if request.user.is_authenticated else None
    if member is not None:
        contributor.member = member
        contributor.save(update_fields=["member"])
    return {
        "contributor": str(contributor.id),
        "upload_key": upload_key,
        "withdrawal_token": token,
    }


@require_POST
@api_view
def start_upload(request: HttpRequest) -> dict[str, object]:
    up = services.start_upload(_contributor(request), json_body(request))
    return {"upload": str(up.id), "offset": 0}


@require_http_methods(["GET", "PUT"])
@api_view
def upload(request: HttpRequest, upload_id: str) -> dict[str, object]:
    contributor = _contributor(request)
    try:
        up = UploadSession.objects.get(id=upload_id, contributor=contributor)
    except (UploadSession.DoesNotExist, ValueError) as e:
        raise ApiError("unknown upload", 404, "not_found") from e
    if request.method == "PUT":
        try:
            offset = int(request.GET.get("offset", "-1"))
        except ValueError as e:
            raise ApiError("invalid offset") from e
        services.write_chunk(up, offset, request.body)
    return {"upload": str(up.id), "offset": up.received, "complete": up.completed_at is not None}


@require_POST
@api_view
def complete(request: HttpRequest, upload_id: str) -> dict[str, object]:
    contributor = _contributor(request)
    try:
        up = UploadSession.objects.get(id=upload_id, contributor=contributor)
    except (UploadSession.DoesNotExist, ValueError) as e:
        raise ApiError("unknown upload", 404, "not_found") from e
    return services.complete_upload(up)


@require_POST
@api_view
def suggestion(request: HttpRequest) -> dict[str, str]:
    s = services.create_suggestion(_contributor(request), json_body(request))
    return {"suggestion": str(s.id)}


@require_POST
@api_view
def withdraw(request: HttpRequest) -> dict[str, int]:
    ratelimit.hit("withdraw", "global", limit=60, window=60)
    token = json_body(request).get("token")
    if not isinstance(token, str):
        raise ApiError("token is required")
    return {"deleted_recordings": services.withdraw(token)}
