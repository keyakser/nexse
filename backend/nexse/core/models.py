"""Varieties, consent text versions and the admin audit log."""

from __future__ import annotations

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class Direction(models.TextChoices):
    LTR = "ltr", "Left to right"
    RTL = "rtl", "Right to left"


class Script(models.TextChoices):
    LATIN = "latn", "Latin"
    ARABIC = "arab", "Arabic"


class Variety(models.Model):
    """A Kurdish variety, as contributors self-identify it.

    Nexşe takes no position on whether a variety is a "dialect" or a
    "language". Adding a variety is a data change (admin or fixture), never a
    code change.
    """

    code = models.SlugField(max_length=16, unique=True, help_text="e.g. ISO 639-3: kmr, ckb")
    # {"en": "...", "tr": "...", "kmr": "..."}. Kurdish names come from humans.
    names = models.JSONField(default=dict)
    script = models.CharField(max_length=8, choices=Script.choices)
    direction = models.CharField(max_length=3, choices=Direction.choices)
    is_active = models.BooleanField(default=False, help_text="Open for recording")
    sort_order = models.PositiveSmallIntegerField(default=100)

    class Meta:
        ordering = ["sort_order", "code"]
        verbose_name_plural = "varieties"

    def __str__(self) -> str:
        return self.names.get("en") or self.code


class ConsentVersion(models.Model):
    """A versioned consent text. Recordings point to the version they used.

    Texts are never edited after ``effective_from``; publish a new version.
    """

    version = models.CharField(max_length=32, unique=True)
    effective_from = models.DateField()
    # {"en": "...", "tr": "...", "kmr": "[KMR_TRANSLATION_NEEDED] ..."}
    texts = models.JSONField(default=dict)
    is_current = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-effective_from"]
        constraints = [
            models.UniqueConstraint(
                fields=["is_current"],
                condition=models.Q(is_current=True),
                name="one_current_consent_version",
            )
        ]

    def __str__(self) -> str:
        return self.version

    def in_use(self) -> bool:
        return self.pk is not None and self.contributor_set.exists()  # type: ignore[attr-defined]

    def save(self, *args, **kwargs):  # type: ignore[no-untyped-def]
        """Texts are immutable once anyone has consented to this version."""
        if self.pk is not None:
            old = type(self).objects.filter(pk=self.pk).values("texts", "version").first()
            if old and (old["texts"] != self.texts or old["version"] != self.version) and self.in_use():
                raise ValidationError("This consent version is in use; create a new version instead.")
        super().save(*args, **kwargs)

    def make_current(self) -> None:
        from django.db import transaction

        with transaction.atomic():
            type(self).objects.filter(is_current=True).exclude(pk=self.pk).update(is_current=False)
            self.is_current = True
            super().save(update_fields=["is_current"])


class AuditLog(models.Model):
    """Admin/moderator actions. Must never contain personal data.

    ``details`` holds ids and field names only, never values typed by
    contributors (no locality notes, no written forms, no pseudonyms).
    """

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    action = models.CharField(max_length=64)
    object_type = models.CharField(max_length=64)
    object_id = models.CharField(max_length=64, blank=True)
    details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.action} {self.object_type}:{self.object_id}"
