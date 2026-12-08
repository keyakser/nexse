"""Import a prompt set file (YAML or CSV) written by linguists.

python manage.py import_prompts /app/prompts/sets/kmr/2027.01.yaml --activate
"""

from django.core.management.base import BaseCommand, CommandError

from nexse.prompts.importer import PromptImportError, import_prompt_set


class Command(BaseCommand):
    help = "Import a versioned prompt set (see prompts/README.md)."

    def add_arguments(self, parser):  # type: ignore[no-untyped-def]
        parser.add_argument("path")
        parser.add_argument("--activate", action="store_true", help="Make it the active set")

    def handle(self, *args, **opts):  # type: ignore[no-untyped-def]
        try:
            pset = import_prompt_set(opts["path"], activate=opts["activate"])
        except (PromptImportError, OSError) as e:
            raise CommandError(str(e)) from e
        self.stdout.write(
            self.style.SUCCESS(f"imported {pset} ({pset.prompts.count()} prompts, status {pset.status})")
        )
