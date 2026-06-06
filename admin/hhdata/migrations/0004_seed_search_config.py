from django.db import migrations

from parser.search import DEFAULT_EXCLUDED_TEXT


def seed_search_config(apps, schema_editor) -> None:
    SearchConfig = apps.get_model("hhdata", "SearchConfig")
    SearchConfig.objects.get_or_create(
        id=1,
        defaults={
            "text": "Python",
            "excluded_text": DEFAULT_EXCLUDED_TEXT,
            "salary": "200000",
            "experience": "between3And6",
            "search_fields": "name,company_name,description",
        },
    )


class Migration(migrations.Migration):

    dependencies = [
        ("hhdata", "0003_alter_collectionstats_options_alter_vacancy_options_and_more"),
    ]

    operations = [
        migrations.RunPython(seed_search_config, migrations.RunPython.noop),
    ]
