from django.db import migrations, models

from parser.search import DEFAULT_COVER_LETTER


def seed_recommendations_search_config(apps, schema_editor) -> None:
    SearchConfig = apps.get_model("hhdata", "SearchConfig")
    SearchConfig.objects.get_or_create(
        source="recommendations",
        defaults={
            "alias": "Подборка под резюме",
            "is_active": False,
            "text": "",
            "excluded_text": "",
            "salary": None,
            "experience": "",
            "search_fields": "name",
            "cover_letter": DEFAULT_COVER_LETTER,
        },
    )


class Migration(migrations.Migration):

    dependencies = [
        ("hhdata", "0013_vacancy_dead_required_action_defaults"),
    ]

    operations = [
        migrations.AddField(
            model_name="searchconfig",
            name="source",
            field=models.CharField(
                choices=[
                    ("search", "Поиск по запросу"),
                    ("recommendations", "Подборка под резюме"),
                ],
                default="search",
                max_length=32,
                verbose_name="Источник",
            ),
        ),
        migrations.AddConstraint(
            model_name="searchconfig",
            constraint=models.UniqueConstraint(
                condition=models.Q(("source", "recommendations")),
                fields=("source",),
                name="unique_recommendations_search_config",
            ),
        ),
        migrations.RunPython(
            seed_recommendations_search_config,
            migrations.RunPython.noop,
        ),
    ]
