"""Versioned dataset releases (built in milestone 7)."""

from __future__ import annotations

from django.db import models


class Release(models.Model):
    version = models.CharField(max_length=32, unique=True, help_text="e.g. v2027.01")
    released_on = models.DateField()
    license = models.CharField(max_length=32)
    counts = models.JSONField(default=dict)
    checksum_sha256 = models.CharField(max_length=64, blank=True)
    # Number of recordings excluded because of withdrawals since last release.
    withdrawals_excluded = models.PositiveIntegerField(default=0)
    changelog = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-released_on"]

    def __str__(self) -> str:
        return self.version
