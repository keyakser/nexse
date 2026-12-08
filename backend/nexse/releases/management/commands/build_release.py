"""python manage.py build_release v2027.01 --out /data/releases [--archive]"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from nexse.releases.builder import ReleaseError, build


class Command(BaseCommand):
    help = "Build a versioned dataset release (consent, withdrawals and k-anonymity applied)."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("release_version", help="e.g. v2027.01")
        parser.add_argument("--out", default="/data/releases", help="Output directory")
        parser.add_argument("--archive", action="store_true", help="Also write a .tar.gz")
        parser.add_argument("--no-audio", action="store_true", help="Metadata only (for checks)")
        parser.add_argument("--dry-run", action="store_true", help="Only print what would be released")
        parser.add_argument("--changelog", default="")

    def handle(self, *args: Any, **opts: Any) -> None:
        out = Path(opts["out"])
        out.mkdir(parents=True, exist_ok=True)
        try:
            res = build(
                opts["release_version"],
                out,
                include_audio=not opts["no_audio"],
                archive=opts["archive"],
                dry_run=opts["dry_run"],
                changelog=opts["changelog"],
            )
        except ReleaseError as e:
            raise CommandError(str(e)) from e
        self.stdout.write(json.dumps(res.counts, indent=2))
        if res.release:
            self.stdout.write(self.style.SUCCESS(f"Release {res.release.version} written to {res.path}"))
            self.stdout.write(f"sha256 {res.release.checksum_sha256}")
