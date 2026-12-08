from django.contrib import admin, messages

from nexse.core.admin_audit import AuditedAdmin, log
from nexse.core.models import AuditLog, ConsentVersion, Variety


@admin.register(Variety)
class VarietyAdmin(AuditedAdmin, admin.ModelAdmin):
    list_display = ["code", "__str__", "script", "direction", "is_active"]
    list_filter = ["is_active"]


@admin.register(ConsentVersion)
class ConsentVersionAdmin(AuditedAdmin, admin.ModelAdmin):
    """Consent texts are immutable once used: publish a new version instead."""

    list_display = ["version", "effective_from", "is_current", "contributors"]
    readonly_fields = ["is_current", "created_at"]
    actions = ["make_current"]

    @admin.display(description="Contributors")
    def contributors(self, obj):  # type: ignore[no-untyped-def]
        return obj.contributor_set.count()

    def get_readonly_fields(self, request, obj=None):  # type: ignore[no-untyped-def]
        fields = list(super().get_readonly_fields(request, obj))
        if obj is not None and obj.in_use():
            fields += ["version", "effective_from", "texts"]
        return fields

    def has_delete_permission(self, request, obj=None):  # type: ignore[no-untyped-def]
        return obj is None or not obj.in_use()

    @admin.action(description="Make the selected version current")
    def make_current(self, request, queryset):  # type: ignore[no-untyped-def]
        if queryset.count() != 1:
            self.message_user(request, "Select exactly one version.", messages.ERROR)
            return
        cv = queryset.get()
        cv.make_current()
        log(request, "consent.make_current", cv)
        self.message_user(request, f"Consent version {cv.version} is now current.")


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ["created_at", "actor", "action", "object_type", "object_id", "details"]
    list_filter = ["action", "object_type"]
    date_hierarchy = "created_at"

    def has_add_permission(self, request):  # type: ignore[no-untyped-def]
        return False

    def has_change_permission(self, request, obj=None):  # type: ignore[no-untyped-def]
        return False

    def has_delete_permission(self, request, obj=None):  # type: ignore[no-untyped-def]
        return False


admin.site.site_header = "Nexşe administration"
admin.site.site_title = "Nexşe admin"
admin.site.index_title = "Administration (translation status: /admin/translations/)"
