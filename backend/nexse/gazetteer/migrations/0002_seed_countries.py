"""Seed the four countries and the local terms for their two levels.

Terms follow the table in the project brief. Kurdish terms other than those
given there are placeholders for translators. Adding a country later is a
data change (admin or a new data migration), not a code change.
"""

from django.db import migrations

TODO = "[TRANSLATION_NEEDED]"

COUNTRIES = [
    ("TR", "TUR", 10,
     {"en": "Turkey", "tr": "Türkiye", "kmr": TODO},
     {"en": "Province", "tr": "İl", "kmr": "Parêzga", "ckb": TODO},
     {"en": "District", "tr": "İlçe", "kmr": "Qeza", "ckb": TODO}),
    ("IQ", "IRQ", 20,
     {"en": "Iraq", "tr": "Irak", "kmr": TODO},
     {"en": "Governorate", "tr": "Muhafaza", "ar": "محافظة", "kmr": "Parêzga", "ckb": TODO},
     {"en": "District", "tr": "Kaza", "ar": "قضاء", "kmr": "Qeza", "ckb": TODO}),
    ("IR", "IRN", 30,
     {"en": "Iran", "tr": "İran", "kmr": TODO},
     {"en": "Province", "tr": "Eyalet (ostan)", "fa": "استان", "kmr": "Parêzga", "ckb": TODO},
     {"en": "County", "tr": "Şehristan", "fa": "شهرستان", "kmr": TODO, "ckb": TODO}),
    ("SY", "SYR", 40,
     {"en": "Syria", "tr": "Suriye", "kmr": TODO},
     {"en": "Governorate", "tr": "Muhafaza", "ar": "محافظة", "kmr": TODO, "ckb": TODO},
     {"en": "District", "tr": "İlçe (mıntıka)", "ar": "منطقة", "kmr": TODO, "ckb": TODO}),
]


def seed(apps, schema_editor):
    Country = apps.get_model("gazetteer", "Country")
    for code, iso3, sort, names, l1, l2 in COUNTRIES:
        Country.objects.update_or_create(
            code=code,
            defaults={"iso3": iso3, "sort_order": sort, "names": names,
                      "level1_terms": l1, "level2_terms": l2, "is_active": True},
        )


class Migration(migrations.Migration):
    dependencies = [("gazetteer", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
