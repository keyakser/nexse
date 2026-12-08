from django.contrib import admin

from nexse.releases.models import Release


@admin.register(Release)
class ReleaseAdmin(admin.ModelAdmin):
    list_display = ["version", "released_on", "license", "withdrawals_excluded", "checksum_sha256"]
    readonly_fields = [
        "version",
        "released_on",
        "license",
        "counts",
        "checksum_sha256",
        "withdrawals_excluded",
    ]

    def has_add_permission(self, request):  # type: ignore[no-untyped-def]
        return False  # releases are built with `manage.py build_release`
