from django.db import migrations


def seed_singletons(apps, schema_editor) -> None:
    Cookies = apps.get_model("hhdata", "Cookies")
    CollectionStats = apps.get_model("hhdata", "CollectionStats")
    Cookies.objects.get_or_create(id=1, defaults={"value": []})
    CollectionStats.objects.get_or_create(id=1)


class Migration(migrations.Migration):

    dependencies = [
        ("hhdata", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_singletons, migrations.RunPython.noop),
    ]
