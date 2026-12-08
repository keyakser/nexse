"""Small helpers for the JSON API (plain Django views, no extra framework)."""

from __future__ import annotations

import json
from collections.abc import Callable
from functools import wraps
from typing import Any

from django.http import HttpRequest, JsonResponse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET


class ApiError(Exception):
    def __init__(self, message: str, status: int = 400, code: str = "invalid"):
        super().__init__(message)
        self.status = status
        self.code = code


def json_body(request: HttpRequest, max_bytes: int = 64 * 1024) -> dict[str, Any]:
    if len(request.body) > max_bytes:
        raise ApiError("request too large", 413, "too_large")
    try:
        data = json.loads(request.body or b"{}")
    except (ValueError, UnicodeDecodeError) as e:
        raise ApiError("invalid JSON") from e
    if not isinstance(data, dict):
        raise ApiError("JSON object expected")
    return data


def api_view(fn: Callable[..., Any]) -> Callable[..., JsonResponse]:
    """Turn ApiError into JSON responses; dict results into JsonResponse."""

    @wraps(fn)
    def wrapper(request: HttpRequest, *args: Any, **kwargs: Any) -> JsonResponse:
        try:
            result = fn(request, *args, **kwargs)
        except ApiError as e:
            return JsonResponse({"error": e.code, "detail": str(e)}, status=e.status)
        if isinstance(result, JsonResponse):
            return result
        return JsonResponse(result, safe=not isinstance(result, list))

    return wrapper


def req_str(data: dict[str, Any], key: str, max_len: int = 200, required: bool = False) -> str:
    value = data.get(key, "")
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise ApiError(f"{key} must be a string")
    value = value.strip()
    if required and not value:
        raise ApiError(f"{key} is required")
    if len(value) > max_len:
        raise ApiError(f"{key} is too long")
    return value


def req_bool(data: dict[str, Any], key: str) -> bool:
    value = data.get(key, False)
    if not isinstance(value, bool):
        raise ApiError(f"{key} must be true or false")
    return value


@require_GET
@ensure_csrf_cookie
def csrf(request: HttpRequest) -> JsonResponse:
    """Sets the CSRF cookie for the single-page app."""
    return JsonResponse({"ok": True})
