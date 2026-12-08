"""Enable pg_trgm for fast substring search on folded names."""

from django.contrib.postgres.operations import TrigramExtension
from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("gazetteer", "0002_seed_countries")]
    operations = [TrigramExtension()]
