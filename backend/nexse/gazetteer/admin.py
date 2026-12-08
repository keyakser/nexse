from django.contrib import admin
from django.db.models import Exists, OuterRef, QuerySet

from nexse.core.admin_audit import AuditedAdmin, log
from nexse.gazetteer.models import (
    Country,
    District,
    GazetteerSource,
    GazetteerVersion,
    NameStatus,
    PlaceName,
    Province,
)


class MissingKurdishNameFilter(admin.SimpleListFilter):
    """The "missing Kurdish name" queue for moderators."""

    title = "Kurdish name"
    parameter_name = "kurdish_name"

    def lookups(self, request, model_admin):  # type: ignore[no-untyped-def]
        return [("missing", "Missing (no accepted name)"), ("present", "Present")]

    def queryset(self, request, queryset: QuerySet):  # type: ignore[no-untyped-def, type-arg]
        field = "province" if queryset.model is Province else "district"
        accepted = PlaceName.objects.filter(**{field: OuterRef("pk")}, status=NameStatus.ACCEPTED)
        if self.value() == "missing":
            return queryset.filter(~Exists(accepted))
        if self.value() == "present":
            return queryset.filter(Exists(accepted))
        return queryset


class PlaceNameInline(admin.TabularInline):
    model = PlaceName
    extra = 1
    fields = ["variety", "script", "name", "source", "source_ref", "status"]


class UnitAdmin(AuditedAdmin, admin.ModelAdmin):
    list_display = ["id", "official_name_latin", "official_name", "country", "is_focus", "superseded_in"]
    list_filter = ["country", "is_focus", MissingKurdishNameFilter, "superseded_in"]
    search_fields = ["id", "official_name_latin", "official_name", "search_text"]
    readonly_fields = [
        "introduced_in",
        "superseded_in",
        "superseded_by",
        "source_code",
        "source_ref",
        "search_text",
    ]
    exclude = ["geom", "geom_web", "centroid"]
    inlines = [PlaceNameInline]

    def save_related(self, request, form, formsets, change):  # type: ignore[no-untyped-def]
        super().save_related(request, form, formsets, change)
        form.instance.refresh_search_text()
        form.instance.save(update_fields=["search_text"])


@admin.register(Province)
class ProvinceAdmin(UnitAdmin):
    pass


@admin.register(District)
class DistrictAdmin(UnitAdmin):
    list_display = UnitAdmin.list_display + ["province", "is_public"]
    readonly_fields = UnitAdmin.readonly_fields + ["approved_contributor_count", "is_public"]
    list_select_related = ["province", "country"]


@admin.register(PlaceName)
class PlaceNameAdmin(AuditedAdmin, admin.ModelAdmin):
    list_display = ["name", "variety", "script", "province", "district", "source", "source_ref", "status"]
    list_editable = ["status"]
    list_select_related = ["variety", "province", "district"]
    raw_id_fields = ["province", "district"]
    list_filter = ["status", "source", "variety"]
    search_fields = ["name", "name_folded", "source_ref"]
    actions = ["accept", "reject"]

    @admin.action(description="Accept selected names")
    def accept(self, request, queryset):  # type: ignore[no-untyped-def]
        self._set(request, queryset, NameStatus.ACCEPTED)

    @admin.action(description="Reject selected names")
    def reject(self, request, queryset):  # type: ignore[no-untyped-def]
        self._set(request, queryset, NameStatus.REJECTED)

    def _set(self, request, queryset, status):  # type: ignore[no-untyped-def]
        for n in queryset.exclude(status=status):
            log(request, f"placename.{status}", n, previous=n.status)
        queryset.update(status=status)


@admin.register(Country)
class CountryAdmin(AuditedAdmin, admin.ModelAdmin):
    pass


@admin.register(GazetteerVersion)
class GazetteerVersionAdmin(AuditedAdmin, admin.ModelAdmin):
    pass


@admin.register(GazetteerSource)
class GazetteerSourceAdmin(admin.ModelAdmin):
    list_display = ["name", "gazetteer_version", "license", "unit_count", "imported_at"]
    list_filter = ["gazetteer_version", "kind", "country_code"]
