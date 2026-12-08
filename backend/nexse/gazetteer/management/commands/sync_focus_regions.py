from django.conf import settings
from django.core.management.base import BaseCommand

from nexse.gazetteer.focus import sync_focus_regions


class Command(BaseCommand):
    help = "Apply config/focus_regions.yaml to the gazetteer (suggested regions)."

    def add_arguments(self, parser):  # type: ignore[no-untyped-def]
        parser.add_argument("--file", default=settings.NEXSE["FOCUS_REGIONS_FILE"])

    def handle(self, *args, **opts):  # type: ignore[no-untyped-def]
        unmatched = sync_focus_regions(opts["file"])
        for u in unmatched:
            self.stderr.write(self.style.WARNING(f"no match for {u}"))
        self.stdout.write(self.style.SUCCESS(f"focus regions applied ({len(unmatched)} unmatched)"))
