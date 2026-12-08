from django.contrib import admin

from nexse.core.admin_audit import AuditedAdmin
from nexse.validation.models import Flag, Review, Transcript, VariantGroup


class ReadOnly(admin.ModelAdmin):
    def has_add_permission(self, request):  # type: ignore[no-untyped-def]
        return False

    def has_change_permission(self, request, obj=None):  # type: ignore[no-untyped-def]
        return False


@admin.register(Review)
class ReviewAdmin(ReadOnly):
    list_display = ["recording", "reviewer", "decision", "created_at"]
    list_filter = ["decision"]


@admin.register(Transcript)
class TranscriptAdmin(ReadOnly):
    list_display = ["recording", "kind", "language", "version", "author_role", "created_at"]
    list_filter = ["kind", "language"]


@admin.register(Flag)
class FlagAdmin(ReadOnly):
    list_display = ["recording", "reason", "status", "created_at"]
    list_filter = ["status", "reason"]


@admin.register(VariantGroup)
class VariantGroupAdmin(AuditedAdmin, admin.ModelAdmin):
    list_display = ["label", "representative_form", "prompt", "concept", "created_at"]
    search_fields = ["label", "representative_form"]
