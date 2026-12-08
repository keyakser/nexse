"""Delete unfinished uploads and expired upload keys. Run daily (cron).

docker compose exec web python manage.py cleanup_uploads
"""

from __future__ import annotations

import datetime
from typing import Any

from django.core.management.base import BaseCommand
from django.utils import timezone

from nexse.contributions.models import Contributor, UploadSession
from nexse.contributions.services import _tmp_path


class Command(BaseCommand):
    help = "Remove incomplete uploads older than --days and expired upload keys."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--days", type=int, default=3)

    def handle(self, *args: Any, **opts: Any) -> None:
        cutoff = timezone.now() - datetime.timedelta(days=opts["days"])
        stale = UploadSession.objects.filter(completed_at__isnull=True, created_at__lt=cutoff)
        n = 0
        for up in stale:
            _tmp_path(up).unlink(missing_ok=True)
            n += 1
        stale.delete()
        keys = Contributor.objects.filter(upload_key_expires_at__lt=timezone.now()).exclude(
            upload_key_hash=None
        )
        k = keys.update(upload_key_hash=None, upload_key_expires_at=None)
        self.stdout.write(f"Removed {n} unfinished uploads and {k} expired upload keys.")
