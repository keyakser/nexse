from django.contrib import admin

from nexse.members.models import Member


@admin.register(Member)
class MemberAdmin(admin.ModelAdmin):
    list_display = ["display_name", "show_on_leaderboard", "created_at"]
    search_fields = ["display_name"]
    list_filter = ["show_on_leaderboard"]
    readonly_fields = ["user", "created_at"]
