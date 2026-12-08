from django.contrib import admin, messages
from django.db.models import Count

from nexse.core.admin_audit import AuditedAdmin, log
from nexse.members.models import Member


@admin.register(Member)
class MemberAdmin(AuditedAdmin, admin.ModelAdmin):
    """Members are edited by display name only; the login name stays private."""

    list_display = ["display_name", "show_on_leaderboard", "active", "reviews", "ui_language", "created_at"]
    search_fields = ["display_name"]
    list_filter = ["show_on_leaderboard", "user__is_active", "ui_language"]
    fields = ["display_name", "show_on_leaderboard", "ui_language", "active", "reviews", "created_at"]
    readonly_fields = ["active", "reviews", "created_at"]
    actions = ["suspend", "reactivate", "hide_from_leaderboard"]
    date_hierarchy = "created_at"

    def get_queryset(self, request):  # type: ignore[no-untyped-def]
        return (
            super()
            .get_queryset(request)
            .select_related("user")
            .annotate(n_reviews=Count("user__reviews_made"))
        )

    def has_add_permission(self, request):  # type: ignore[no-untyped-def]
        return False  # members sign up on the site

    @admin.display(description="Active", boolean=True, ordering="user__is_active")
    def active(self, obj):  # type: ignore[no-untyped-def]
        return obj.user.is_active

    @admin.display(description="Reviews", ordering="n_reviews")
    def reviews(self, obj):  # type: ignore[no-untyped-def]
        return getattr(obj, "n_reviews", None)

    @admin.action(description="Suspend selected members (cannot sign in)")
    def suspend(self, request, queryset):  # type: ignore[no-untyped-def]
        for m in queryset.select_related("user"):
            if m.user.is_superuser:
                continue
            m.user.is_active = False
            m.user.save(update_fields=["is_active"])
            log(request, "member.suspend", m)
        self.message_user(request, "Suspended.", messages.WARNING)

    @admin.action(description="Reactivate selected members")
    def reactivate(self, request, queryset):  # type: ignore[no-untyped-def]
        for m in queryset.select_related("user"):
            m.user.is_active = True
            m.user.save(update_fields=["is_active"])
            log(request, "member.reactivate", m)
        self.message_user(request, "Reactivated.")

    @admin.action(description="Remove selected members from the leaderboard")
    def hide_from_leaderboard(self, request, queryset):  # type: ignore[no-untyped-def]
        for m in queryset.filter(show_on_leaderboard=True):
            log(request, "member.leaderboard_off", m)
        queryset.update(show_on_leaderboard=False)
