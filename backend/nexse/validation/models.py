"""Reviews, text layers, variation tags, variant groups and flags.

Text layers and tags are append-only: a correction is a new row with a higher
version, so full history is kept.
"""

from __future__ import annotations

from django.conf import settings
from django.db import models

from nexse.contributions.models import Recording
from nexse.lib.scripts import SCRIPT_CHOICES
from nexse.lib.textfold import fold, nfc
from nexse.prompts.models import Concept, Prompt

User = settings.AUTH_USER_MODEL


class Review(models.Model):
    class Decision(models.TextChoices):
        APPROVE = "approve", "Approve"
        REJECT = "reject", "Reject"

    recording = models.ForeignKey(Recording, on_delete=models.CASCADE, related_name="reviews")
    reviewer = models.ForeignKey(User, on_delete=models.PROTECT, related_name="reviews_made")
    decision = models.CharField(max_length=8, choices=Decision.choices)
    # e.g. ["audio_quality", "prompt_mismatch", "personal_info", "label_implausible"]
    reasons = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            # Independence: one review per reviewer per recording.
            models.UniqueConstraint(fields=["recording", "reviewer"], name="one_review_per_reviewer"),
        ]


class Transcript(models.Model):
    class Kind(models.TextChoices):
        TRANSCRIPT = "transcript", "Transcript"
        STANDARD = "standard_equivalent", "Standard equivalent"
        GLOSS = "gloss", "Gloss"

    recording = models.ForeignKey(Recording, on_delete=models.CASCADE, related_name="transcripts")
    kind = models.CharField(max_length=24, choices=Kind.choices)
    language = models.CharField(max_length=8, help_text="Variety code, or tr/en for glosses")
    script = models.CharField(max_length=8, choices=SCRIPT_CHOICES, blank=True)
    text = models.TextField()
    text_folded = models.TextField(blank=True, editable=False)
    author = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="+")
    author_role = models.CharField(max_length=16, default="validator")
    version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["recording", "kind", "language", "-version"]
        constraints = [
            models.UniqueConstraint(
                fields=["recording", "kind", "language", "version"], name="transcript_version_unique"
            ),
        ]

    def save(self, *args, **kwargs):  # type: ignore[no-untyped-def]
        self.text = nfc(self.text)
        self.text_folded = fold(self.text)
        super().save(*args, **kwargs)


class VariationType(models.TextChoices):
    PHONOLOGICAL = "phonological", "Phonological"
    LEXICAL = "lexical", "Lexical"
    MORPHOLOGICAL = "morphological", "Morphological"
    SYNTACTIC = "syntactic", "Syntactic"
    ORTHOGRAPHIC = "orthographic", "Orthographic"


class VariationTag(models.Model):
    recording = models.ForeignKey(Recording, on_delete=models.CASCADE, related_name="variation_tags")
    type = models.CharField(max_length=16, choices=VariationType.choices)
    note = models.CharField(max_length=500, blank=True)
    author = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="+")
    version = models.PositiveIntegerField(default=1)
    supersedes = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    is_retracted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)


class VariantGroup(models.Model):
    """Manually curated group of forms for a concept/prompt (word maps).

    Never created by automatic clustering. The only automatic help allowed is
    suggesting exact matches after character folding, confirmed by a human.
    """

    concept = models.ForeignKey(Concept, null=True, blank=True, on_delete=models.PROTECT)
    prompt = models.ForeignKey(Prompt, null=True, blank=True, on_delete=models.PROTECT)
    label = models.CharField(max_length=200)
    representative_form = models.CharField(max_length=200, blank=True)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="+")
    version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(concept__isnull=False) | models.Q(prompt__isnull=False),
                name="variantgroup_has_target",
            ),
        ]

    def __str__(self) -> str:
        return self.label


class Flag(models.Model):
    class Reason(models.TextChoices):
        PERSONAL_DATA = "personal_data", "Contains personal data"
        WRITTEN_FORM_PERSONAL = "written_form_personal", "Written form contains personal data"
        ABUSE = "abuse", "Abuse"
        WRONG_LABEL = "wrong_label", "Wrong variety or region"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        RESOLVED = "resolved", "Resolved"

    recording = models.ForeignKey(Recording, on_delete=models.CASCADE, related_name="flags")
    raised_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    reason = models.CharField(max_length=32, choices=Reason.choices)
    note = models.CharField(max_length=500, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)
    resolved_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):  # type: ignore[no-untyped-def]
        self.note = nfc(self.note)
        super().save(*args, **kwargs)
