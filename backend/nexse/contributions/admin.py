"""Operator views of contributions.

Personal fields (pseudonym, gender, locality note, age band) are not shown
here at all: operators do not need them to run the project.
"""

from django.contrib import admin, messages

from nexse.contributions import disclosure, services
from nexse.contributions.models import Contributor, Recording, Suggestion, WithdrawalTombstone
from nexse.core.admin_audit import AuditedAdmin, log


@admin.register(Contributor)
class ContributorAdmin(admin.ModelAdmin):
    list_display = ["id", "variety", "country", "province", "district", "consent_dataset", "created_at"]
    list_filter = ["variety", "country", "consent_dataset", "consent_training", "assisted", "consent_version"]
    search_fields = ["id"]
    fields = [
        "id",
        "variety",
        "country",
        "province",
        "district",
        "consent_version",
        "consent_language",
        "consent_publish_map",
        "consent_dataset",
        "consent_training",
        "assisted",
        "created_at",
    ]
    readonly_fields = fields
    actions = ["erase"]

    def has_add_permission(self, request):  # type: ignore[no-untyped-def]
        return False

    def has_delete_permission(self, request, obj=None):  # type: ignore[no-untyped-def]
        return False  # use the erasure action, which also removes audio and leaves tombstones

    @admin.action(description="Erase selected contributors (verified erasure request)")
    def erase(self, request, queryset):  # type: ignore[no-untyped-def]
        n = 0
        for c in list(queryset):
            n += services.delete_contributor(c, actor=request.user, action="erasure_request")
        self.message_user(request, f"Erased the selected contributors ({n} recordings).")


@admin.register(Recording)
class RecordingAdmin(admin.ModelAdmin):
    list_display = ["id", "kind", "status", "prompt", "variety", "province", "created_at"]
    list_filter = ["status", "kind", "contributor__variety", "contributor__country", "is_local_alternative"]
    search_fields = ["id", "prompt__code"]
    list_select_related = ["prompt", "contributor__variety", "contributor__province"]
    readonly_fields = [f.name for f in Recording._meta.fields]
    actions = ["hide", "unhide"]

    @admin.display(description="Variety")
    def variety(self, obj):  # type: ignore[no-untyped-def]
        return obj.contributor.variety

    @admin.display(description="Province")
    def province(self, obj):  # type: ignore[no-untyped-def]
        return obj.contributor.province

    def has_add_permission(self, request):  # type: ignore[no-untyped-def]
        return False

    def has_delete_permission(self, request, obj=None):  # type: ignore[no-untyped-def]
        return False

    @admin.action(description="Hide selected recordings")
    def hide(self, request, queryset):  # type: ignore[no-untyped-def]
        for r in queryset.exclude(status=Recording.Status.HIDDEN):
            log(request, "recording.hide", r, previous=r.status)
        queryset.update(status=Recording.Status.HIDDEN)
        disclosure.recompute()

    @admin.action(description="Un-hide selected recordings (back to review)")
    def unhide(self, request, queryset):  # type: ignore[no-untyped-def]
        qs = queryset.filter(status=Recording.Status.HIDDEN)
        for r in qs:
            log(request, "recording.unhide", r)
        qs.update(status=Recording.Status.PENDING, approved_at=None)
        self.message_user(request, "Recordings returned to the review queue.", messages.INFO)


@admin.register(Suggestion)
class SuggestionAdmin(AuditedAdmin, admin.ModelAdmin):
    list_display = ["text", "status", "created_at"]
    list_filter = ["status"]
    fields = ["text", "status", "converted_concept", "created_at"]
    readonly_fields = ["text", "created_at"]

    def has_add_permission(self, request):  # type: ignore[no-untyped-def]
        return False


class _ReadOnly(admin.ModelAdmin):
    def has_add_permission(self, request):  # type: ignore[no-untyped-def]
        return False

    def has_change_permission(self, request, obj=None):  # type: ignore[no-untyped-def]
        return False

    def has_delete_permission(self, request, obj=None):  # type: ignore[no-untyped-def]
        return False


@admin.register(WithdrawalTombstone)
class WithdrawalTombstoneAdmin(_ReadOnly):
    """Ids only: kept so withdrawn recordings never re-enter a release."""

    list_display = ["recording_id", "withdrawn_at"]
    date_hierarchy = "withdrawn_at"
