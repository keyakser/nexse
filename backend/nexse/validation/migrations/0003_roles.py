"""Create the reviewer groups. Membership is managed in the admin."""

from django.db import migrations

ROLES = ["validator", "linguist", "moderator"]


def create(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    for name in ROLES:
        Group.objects.get_or_create(name=name)


class Migration(migrations.Migration):
    dependencies = [("validation", "0002_transcript_text_folded"), ("auth", "0012_alter_user_first_name_max_length")]
    operations = [migrations.RunPython(create, migrations.RunPython.noop)]
