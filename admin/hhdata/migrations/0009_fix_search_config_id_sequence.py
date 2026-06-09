from django.db import migrations
from django.db.models import Max


def reset_search_config_id_sequence(apps, schema_editor) -> None:
    if schema_editor.connection.vendor != "postgresql":
        return

    SearchConfig = apps.get_model("hhdata", "SearchConfig")
    max_id = SearchConfig.objects.aggregate(value=Max("id"))["value"] or 0

    with schema_editor.connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT setval(
                pg_get_serial_sequence('search_config', 'id'),
                GREATEST(%s, 1),
                %s
            )
            """,
            [max_id, bool(max_id)],
        )


class Migration(migrations.Migration):

    dependencies = [
        ("hhdata", "0008_vacancy_job_provider"),
    ]

    operations = [
        migrations.RunPython(
            reset_search_config_id_sequence,
            migrations.RunPython.noop,
        ),
    ]
