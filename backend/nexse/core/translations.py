"""Admin page: what still needs a human translator.

Reads locales/*.json and the translatable database fields and counts
[TRANSLATION_NEEDED] placeholders per language. Translations are edited in
the JSON files (via pull requests) or in the admin for database texts.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from django.conf import settings
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render

from nexse.core.models import ConsentVersion, Variety
from nexse.gazetteer.models import Country

PLACEHOLDER = "[TRANSLATION_NEEDED]"


def _needs(v: Any) -> bool:
    return not isinstance(v, str) or not v.strip() or PLACEHOLDER in v


def locale_status() -> list[dict[str, Any]]:
    out = []
    for f in sorted((Path(settings.REPO_DIR) / "locales").glob("*.json")):
        data = json.loads(f.read_text(encoding="utf-8"))
        missing = sorted(k for k, v in data.items() if _needs(v))
        out.append({"lang": f.stem, "total": len(data), "missing": len(missing), "keys": missing[:50]})
    return out


def db_status() -> list[dict[str, Any]]:
    langs = [code for code, _ in settings.LANGUAGES]
    rows: list[dict[str, Any]] = []
    cv = ConsentVersion.objects.filter(is_current=True).first()
    if cv:
        rows.append(
            {
                "what": f"Consent text {cv.version}",
                "missing": [lang for lang in langs if _needs(cv.texts.get(lang))],
            }
        )
    for v in Variety.objects.all():
        rows.append(
            {
                "what": f"Variety name: {v.code}",
                "missing": [lang for lang in langs if _needs(v.names.get(lang))],
            }
        )
    for c in Country.objects.filter(is_active=True):
        for field in ("names", "level1_terms", "level2_terms"):
            rows.append(
                {
                    "what": f"{c.code} {field}",
                    "missing": [lang for lang in langs if _needs(getattr(c, field).get(lang))],
                }
            )
    return rows


def status(request: HttpRequest) -> HttpResponse:
    from django.contrib import admin

    ctx = {
        **admin.site.each_context(request),
        "title": "Translation status",
        "locales": locale_status(),
        "db": db_status(),
    }
    return render(request, "admin/translations.html", ctx)
