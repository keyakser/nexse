"""Public list of dataset releases (version, date, counts, checksum)."""

from __future__ import annotations

from typing import Any

from django.http import HttpRequest

from nexse.core.api import api_view
from nexse.releases.models import Release


@api_view
def releases(request: HttpRequest) -> dict[str, Any]:
    return {
        "releases": [
            {
                "version": r.version,
                "released_on": r.released_on.isoformat(),
                "license": r.license,
                "counts": r.counts,
                "checksum_sha256": r.checksum_sha256,
                "withdrawals_excluded": r.withdrawals_excluded,
                "changelog": r.changelog,
            }
            for r in Release.objects.all()[:50]
        ]
    }
