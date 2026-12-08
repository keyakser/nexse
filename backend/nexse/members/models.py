"""Optional community membership (see ADR 0008).

Recording never needs an account. Members can listen to and vote on other
people's recordings, and may choose to appear on the community leaderboard
under a public display name. The login username is private; the display name
is the only thing ever shown, and only if ``show_on_leaderboard`` is on.
"""

from __future__ import annotations

from django.conf import settings
from django.db import models


class Member(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="member")
    display_name = models.CharField(max_length=40, unique=True)
    show_on_leaderboard = models.BooleanField(default=False)
    ui_language = models.CharField(max_length=8, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return self.display_name
