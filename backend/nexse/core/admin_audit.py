"""Admin mixin that writes changes to the AuditLog (field names only)."""

from __future__ import annotations

from typing import Any

from nexse.core.models import AuditLog


def log(request: Any, action: str, obj: Any, **details: Any) -> None:
    AuditLog.objects.create(
        actor=request.user if request.user.is_authenticated else None,
        action=action,
        object_type=type(obj).__name__.lower(),
        object_id=str(obj.pk),
        details=details,
    )


class AuditedAdmin:
    """Mix into ModelAdmin. Never records values, only which fields changed."""

    def save_model(self, request, obj, form, change):  # type: ignore[no-untyped-def]
        super().save_model(request, obj, form, change)  # type: ignore[misc]
        log(request, "admin.change" if change else "admin.add", obj, fields=sorted(form.changed_data))

    def delete_model(self, request, obj):  # type: ignore[no-untyped-def]
        log(request, "admin.delete", obj)
        super().delete_model(request, obj)  # type: ignore[misc]

    def delete_queryset(self, request, queryset):  # type: ignore[no-untyped-def]
        for obj in queryset:
            log(request, "admin.delete", obj)
        super().delete_queryset(request, queryset)  # type: ignore[misc]
