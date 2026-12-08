"""Contributors, recordings and suggestions.

Privacy rules enforced here (see PRIVACY.md and docs/threat-model.md):
no names, no contact data, no coordinates. Location of speech is province +
district only. The optional locality note is private: never public, never in
a release. Withdrawal deletes the contributor and their recordings; only an
anonymous tombstone remains so later releases can exclude the recording ids.
"""

from __future__ import annotations

import uuid

from django.db import models

from nexse.core.models import ConsentVersion, Variety
from nexse.gazetteer.models import Country, District, Province
from nexse.lib.scripts import SCRIPT_CHOICES
from nexse.lib.textfold import fold, nfc
from nexse.prompts.models import Concept, Prompt


class AgeBand(models.TextChoices):
    A18_29 = "18-29", "18–29"
    A30_49 = "30-49", "30–49"
    A50_69 = "50-69", "50–69"
    A70 = "70+", "70+"


class Contributor(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    pseudonym = models.CharField(max_length=64, blank=True)
    # Set only when a logged-in member records. Never exposed publicly; used to
    # stop self-review, for the member's own statistics and account deletion.
    member = models.ForeignKey(
        "members.Member", null=True, blank=True, on_delete=models.SET_NULL, related_name="contributions"
    )
    age_band = models.CharField(max_length=8, choices=AgeBand.choices, blank=True)
    # Self-described; "prefer_not_to_say" is an explicit value, "" = not answered.
    gender = models.CharField(max_length=64, blank=True)

    variety = models.ForeignKey(Variety, on_delete=models.PROTECT)
    local_speech_label = models.CharField(
        max_length=200, blank=True, help_text="How the contributor names their own speech"
    )
    # Where the speech comes from (not where they live).
    country = models.ForeignKey(Country, on_delete=models.PROTECT)
    province = models.ForeignKey(Province, on_delete=models.PROTECT)
    district = models.ForeignKey(District, null=True, blank=True, on_delete=models.PROTECT)
    # PRIVATE: moderators only, never public, never released.
    private_locality_note = models.CharField(max_length=200, blank=True)
    # Country level only, any country (ISO 3166-1 alpha-2).
    residence_country = models.CharField(max_length=2, blank=True)

    consent_version = models.ForeignKey(ConsentVersion, on_delete=models.PROTECT)
    consent_language = models.CharField(max_length=8)
    consent_publish_map = models.BooleanField()  # (a) required
    consent_dataset = models.BooleanField(default=False)  # (b)
    consent_training = models.BooleanField(default=False)  # (c)

    assisted = models.BooleanField(default=False, help_text="Recorded with a helper")
    withdrawal_token_hash = models.CharField(max_length=64, unique=True)
    # Short-lived key the app uses to upload this contributor's recordings.
    upload_key_hash = models.CharField(max_length=64, unique=True, null=True, blank=True)
    upload_key_expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(consent_publish_map=True),
                name="consent_publish_map_required",
            ),
        ]

    def __str__(self) -> str:
        return str(self.id)


class Recording(models.Model):
    class Kind(models.TextChoices):
        PROMPT = "prompt", "Prompt"
        FREE_SPEECH = "free_speech", "Free speech"
        SPOKEN_CONSENT = "spoken_consent", "Spoken consent (assisted mode)"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending review"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        HIDDEN = "hidden", "Hidden by a moderator"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    contributor = models.ForeignKey(Contributor, on_delete=models.CASCADE, related_name="recordings")
    kind = models.CharField(max_length=16, choices=Kind.choices)
    prompt = models.ForeignKey(Prompt, null=True, blank=True, on_delete=models.PROTECT)
    free_speech_topic = models.CharField(max_length=64, blank=True)
    is_local_alternative = models.BooleanField(default=False)

    # Verbatim, NFC only. Never edited by anyone but the contributor.
    local_written_form = models.TextField(blank=True)
    local_written_script = models.CharField(max_length=8, choices=SCRIPT_CHOICES, blank=True)
    local_written_form_flagged = models.BooleanField(default=False)
    local_written_form_folded = models.TextField(blank=True, editable=False)

    variant_group = models.ForeignKey(
        "validation.VariantGroup",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="recordings",
    )

    # Object-storage keys (milestone 3).
    original_key = models.CharField(max_length=255, blank=True)
    stream_key = models.CharField(max_length=255, blank=True)
    dataset_key = models.CharField(max_length=255, blank=True)
    duration_ms = models.PositiveIntegerField(null=True, blank=True)
    sample_rate = models.PositiveIntegerField(null=True, blank=True)
    checksum_sha256 = models.CharField(max_length=64, blank=True)

    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["status", "created_at"])]
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(kind="prompt") | models.Q(prompt__isnull=False),
                name="prompt_recording_has_prompt",
            ),
            models.CheckConstraint(
                condition=~models.Q(is_local_alternative=True) | models.Q(prompt__isnull=False),
                name="local_alternative_has_prompt",
            ),
        ]

    def save(self, *args, **kwargs):  # type: ignore[no-untyped-def]
        self.local_written_form = nfc(self.local_written_form)
        self.local_written_form_folded = fold(self.local_written_form)
        if "update_fields" in kwargs and kwargs["update_fields"] is not None:
            kwargs["update_fields"] = {*kwargs["update_fields"], "local_written_form_folded"}
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return str(self.id)


class Suggestion(models.Model):
    """A contributor-proposed missing concept or word, for linguists."""

    class Status(models.TextChoices):
        NEW = "new", "New"
        CONVERTED = "converted", "Turned into a prompt"
        REJECTED = "rejected", "Rejected"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    contributor = models.ForeignKey(Contributor, on_delete=models.CASCADE, related_name="suggestions")
    text = models.TextField()
    audio_key = models.CharField(max_length=255, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.NEW)
    converted_concept = models.ForeignKey(Concept, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):  # type: ignore[no-untyped-def]
        self.text = nfc(self.text)
        super().save(*args, **kwargs)


class WithdrawalTombstone(models.Model):
    """What remains after a withdrawal: random recording ids, nothing else.

    Used only to exclude these ids from every future dataset release and to
    count withdrawals in the release changelog.
    """

    recording_id = models.UUIDField(unique=True)
    withdrawn_at = models.DateTimeField(auto_now_add=True)


class UploadSession(models.Model):
    """A resumable upload of one audio file. Chunks go to a temporary file."""

    class Kind(models.TextChoices):
        PROMPT = "prompt", "Prompt"
        FREE_SPEECH = "free_speech", "Free speech"
        SPOKEN_CONSENT = "spoken_consent", "Spoken consent"
        SUGGESTION = "suggestion", "Suggestion audio"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    contributor = models.ForeignKey(Contributor, on_delete=models.CASCADE, related_name="uploads")
    kind = models.CharField(max_length=16, choices=Kind.choices)
    # Metadata of the recording to create when the upload completes.
    meta = models.JSONField(default=dict)
    size = models.PositiveIntegerField()
    sha256 = models.CharField(max_length=64)
    received = models.PositiveIntegerField(default=0)
    recording = models.OneToOneField(
        Recording, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
