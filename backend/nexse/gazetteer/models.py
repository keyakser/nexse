"""Two-level administrative gazetteer: country → level 1 → level 2.

Generic names in code (Province = level 1, District = level 2); the local
term for each level is stored per country (``Country.level1_terms``).

Ids are stable forever. When a source changes boundaries, old units are
marked ``superseded_by`` and kept, so existing recordings never lose their
location.
"""

from __future__ import annotations

from django.contrib.gis.db import models as gis
from django.contrib.postgres.indexes import GinIndex
from django.db import models

from nexse.core.models import Script, Variety
from nexse.lib.textfold import fold


class GazetteerVersion(models.Model):
    version = models.CharField(max_length=32, unique=True, help_text="e.g. 2026.12-1")
    created_at = models.DateTimeField(auto_now_add=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.version


class GazetteerSource(models.Model):
    """Provenance of every imported file: what, where from, licence, checksum."""

    gazetteer_version = models.ForeignKey(GazetteerVersion, on_delete=models.PROTECT, related_name="sources")
    name = models.CharField(max_length=128, help_text="e.g. geoBoundaries gbOpen TUR ADM2")
    kind = models.CharField(max_length=32, help_text="geoboundaries | osm-names | team-list")
    country_code = models.CharField(max_length=2, blank=True)
    level = models.PositiveSmallIntegerField(null=True, blank=True)
    url = models.URLField(max_length=500)
    license = models.CharField(max_length=128)
    license_url = models.URLField(max_length=500, blank=True)
    attribution = models.TextField(blank=True)
    imported_at = models.DateTimeField(auto_now_add=True)
    checksum_sha256 = models.CharField(max_length=64)
    unit_count = models.PositiveIntegerField(default=0)
    metadata = models.JSONField(default=dict, blank=True)

    def __str__(self) -> str:
        return f"{self.name} ({self.gazetteer_version})"


class Country(models.Model):
    code = models.CharField(max_length=2, primary_key=True, help_text="ISO 3166-1 alpha-2")
    iso3 = models.CharField(max_length=3, unique=True)
    names = models.JSONField(default=dict)
    # Local terms for each level, per UI language: {"tr": "İl", "en": "Province"}
    level1_terms = models.JSONField(default=dict)
    level2_terms = models.JSONField(default=dict)
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=100)

    class Meta:
        ordering = ["sort_order", "code"]
        verbose_name_plural = "countries"

    def __str__(self) -> str:
        return self.names.get("en") or self.code


class AdminUnit(models.Model):
    """Fields shared by provinces and districts."""

    id = models.CharField(max_length=64, primary_key=True, help_text="Stable id, never reused")
    country = models.ForeignKey(Country, on_delete=models.PROTECT)
    # Name in the country's official script (Arabic for IQ/SY, Persian for IR).
    official_name = models.CharField(max_length=200, blank=True)
    # Latin transliteration as given by the boundary source.
    official_name_latin = models.CharField(max_length=200)
    source_code = models.CharField(max_length=32, blank=True, help_text="e.g. ISO 3166-2")
    source_ref = models.CharField(max_length=64, blank=True, help_text="Source feature id")
    # Display names in non-Kurdish UI languages ({"tr": ..., "en": ..., "ar": ..., "fa": ...}),
    # taken from existing Wikidata labels. Kurdish names live in PlaceName.
    display_names = models.JSONField(default=dict, blank=True)
    wikidata_id = models.CharField(max_length=16, blank=True)
    geom = gis.MultiPolygonField(srid=4326)
    geom_web = gis.MultiPolygonField(srid=4326, help_text="Topology-preserving simplification")
    centroid = gis.PointField(srid=4326, help_text="Point on surface, for markers")
    introduced_in = models.ForeignKey(GazetteerVersion, on_delete=models.PROTECT, related_name="+")
    superseded_in = models.ForeignKey(
        GazetteerVersion, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    is_focus = models.BooleanField(default=False, help_text="From config/focus_regions.yaml")
    # Folded official + Kurdish names, rebuilt by refresh_search_text().
    search_text = models.TextField(blank=True, default="")

    class Meta:
        abstract = True
        ordering = ["country", "official_name_latin"]

    def __str__(self) -> str:
        return self.official_name_latin

    @property
    def is_superseded(self) -> bool:
        return self.superseded_in_id is not None

    def refresh_search_text(self) -> None:
        names = [self.official_name, self.official_name_latin]
        names += [n.name for n in self.names.all()]  # type: ignore[attr-defined]
        names += list((self.display_names or {}).values())
        self.search_text = " | ".join(fold(n) for n in names if n)


class Province(AdminUnit):
    """Level 1: il / governorate / ostan / muhafaza."""

    superseded_by = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="successors"
    )
    # Cached k-anonymity result for province-level aggregates.
    approved_contributor_count = models.PositiveIntegerField(default=0)
    is_public = models.BooleanField(default=False)

    class Meta(AdminUnit.Meta):
        indexes = [
            models.Index(fields=["country", "is_focus"]),
            GinIndex(fields=["search_text"], name="province_search_trgm", opclasses=["gin_trgm_ops"]),
        ]


class District(AdminUnit):
    """Level 2: ilçe / qada / shahrestan / mintaqa."""

    province = models.ForeignKey(Province, on_delete=models.PROTECT, related_name="districts")
    superseded_by = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="successors"
    )
    # Cached result of the k-anonymity rule (nexse.lib.kanon), recomputed
    # whenever a contributor is approved or withdraws.
    approved_contributor_count = models.PositiveIntegerField(default=0)
    is_public = models.BooleanField(default=False)

    class Meta(AdminUnit.Meta):
        indexes = [
            models.Index(fields=["province", "is_public"]),
            GinIndex(fields=["search_text"], name="district_search_trgm", opclasses=["gin_trgm_ops"]),
        ]


class NameSource(models.TextChoices):
    OSM = "osm", "OpenStreetMap"
    TEAM = "team", "Project team list"
    MODERATOR = "moderator", "Moderator"
    WIKIDATA = "wikidata", "Wikidata"
    WIKTIONARY = "wiktionary", "Wîkîferheng (ku.wiktionary.org)"


class NameStatus(models.TextChoices):
    ACCEPTED = "accepted", "Accepted"
    PENDING = "pending", "Pending review"
    REJECTED = "rejected", "Rejected"


class PlaceName(models.Model):
    """A Kurdish name for a province or district, with provenance.

    Never invented or machine-translated: every row comes from OSM tags,
    Wikidata or Wîkîferheng labels, a list supplied by the project team, or a
    moderator.
    """

    province = models.ForeignKey(
        Province, null=True, blank=True, on_delete=models.CASCADE, related_name="names"
    )
    district = models.ForeignKey(
        District, null=True, blank=True, on_delete=models.CASCADE, related_name="names"
    )
    variety = models.ForeignKey(Variety, on_delete=models.PROTECT)
    script = models.CharField(max_length=8, choices=Script.choices)
    name = models.CharField(max_length=200)
    name_folded = models.CharField(max_length=200, editable=False)
    source = models.CharField(max_length=16, choices=NameSource.choices)
    source_ref = models.CharField(max_length=128, blank=True, help_text="e.g. osm:relation/123")
    status = models.CharField(max_length=16, choices=NameStatus.choices, default=NameStatus.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(province__isnull=False, district__isnull=True)
                    | models.Q(province__isnull=True, district__isnull=False)
                ),
                name="placename_exactly_one_unit",
            ),
            models.UniqueConstraint(
                fields=["province", "district", "variety", "script", "name"],
                name="placename_unique",
                nulls_distinct=False,
            ),
        ]

    def save(self, *args, **kwargs):  # type: ignore[no-untyped-def]
        self.name_folded = fold(self.name)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.name
