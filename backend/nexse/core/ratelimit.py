"""Rate limiting without IP addresses.

The proxy never forwards client addresses (docs/decisions/0006), so limits are
keyed by what the app does know: a hashed upload key, or a global bucket for
anonymous actions such as creating a contributor or trying a withdrawal token.
Keys are hashed and expire within the window.
"""

from __future__ import annotations

import hashlib
import time

from django.core.cache import cache

from nexse.core.api import ApiError


def _key(scope: str, ident: str, window: int) -> str:
    bucket = int(time.time() // window)
    digest = hashlib.sha256(f"{scope}:{ident}".encode()).hexdigest()[:24]
    return f"rl:{scope}:{digest}:{bucket}"


def hit(scope: str, ident: str, limit: int, window: int) -> None:
    """Count one action; raise 429 when ``limit`` is exceeded in ``window`` s."""
    key = _key(scope, ident, window)
    if cache.add(key, 1, timeout=window + 1):
        count = 1
    else:
        try:
            count = cache.incr(key)
        except ValueError:  # expired between add and incr
            cache.add(key, 1, timeout=window + 1)
            count = 1
    if count > limit:
        raise ApiError("too many requests, please try again later", 429, "rate_limited")
