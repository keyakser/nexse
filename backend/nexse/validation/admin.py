from django.contrib import admin, messages

from nexse.core.admin_audit import AuditedAdmin
from nexse.validation import services
from nexse.validation.models import Flag, Review, Transcript, VariantGroup, VariationTag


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
    actions = ["dismiss", "hide_recording", "hide_written_form"]

    def _resolve(self, request, queryset, action):  # type: ignore[no-untyped-def]
        n = 0
        for f in queryset.filter(status=Flag.Status.OPEN).select_related("recording"):
            services.resolve_flag(f, request.user, action)
            n += 1
        self.message_user(request, f"Resolved {n} flag(s).", messages.SUCCESS)

    @admin.action(description="Dismiss selected flags")
    def dismiss(self, request, queryset):  # type: ignore[no-untyped-def]
        self._resolve(request, queryset, "dismiss")

    @admin.action(description="Resolve: hide the recording")
    def hide_recording(self, request, queryset):  # type: ignore[no-untyped-def]
        self._resolve(request, queryset, "hide_recording")

    @admin.action(description="Resolve: hide the written form")
    def hide_written_form(self, request, queryset):  # type: ignore[no-untyped-def]
        self._resolve(request, queryset, "hide_written_form")


@admin.register(VariationTag)
class VariationTagAdmin(ReadOnly):
    list_display = ["recording", "type", "version", "is_retracted", "created_at"]
    list_filter = ["type", "is_retracted"]


@admin.register(VariantGroup)
class VariantGroupAdmin(AuditedAdmin, admin.ModelAdmin):
    list_display = ["label", "representative_form", "prompt", "concept", "created_at"]
    search_fields = ["label", "representative_form"]
