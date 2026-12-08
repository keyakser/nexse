"""Seed the varieties in scope.

English and Turkish names are written by the developers. Endonyms ("self")
are the ones given in the project brief; anything else in a Kurdish variety
is left as a marked placeholder for human translators. Only Kurmanji is
active (open for recording) at launch.
"""

from django.db import migrations

TODO = "[TRANSLATION_NEEDED]"

VARIETIES = [
    # code, script, direction, active, sort, names
    ("kmr", "latn", "ltr", True, 10,
     {"en": "Kurmanji", "tr": "Kurmanci", "self": "Kurmancî", "kmr": "Kurmancî"}),
    ("ckb", "arab", "rtl", False, 20,
     {"en": "Sorani", "tr": "Sorani", "self": "Soranî", "ckb": TODO}),
    ("zza", "latn", "ltr", False, 30,
     {"en": "Zazaki", "tr": "Zazaca", "self": "Zazaki / Kirmancki / Dimilki", "zza": TODO}),
    ("hac", "arab", "rtl", False, 40,
     {"en": "Hawrami / Gorani", "tr": "Hevrami / Gorani", "self": "Hawrami / Gorani"}),
    ("sdh", "arab", "rtl", False, 50,
     {"en": "Southern Kurdish", "tr": "Güney Kürtçesi", "self": TODO}),
]


def seed(apps, schema_editor):
    Variety = apps.get_model("core", "Variety")
    for code, script, direction, active, sort, names in VARIETIES:
        Variety.objects.update_or_create(
            code=code,
            defaults={"script": script, "direction": direction, "is_active": active,
                      "sort_order": sort, "names": names},
        )


class Migration(migrations.Migration):
    dependencies = [("core", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
