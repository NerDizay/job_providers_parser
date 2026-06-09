from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("hhdata", "0012_vacancy_status_checked_at"),
    ]

    operations = [
        migrations.AlterField(
            model_name="vacancy",
            name="dead",
            field=models.BooleanField(
                db_default=False,
                default=False,
                verbose_name="Недоступна",
            ),
        ),
        migrations.AlterField(
            model_name="vacancy",
            name="required_action",
            field=models.IntegerField(
                choices=[(0, "Нет"), (1, "Страница с вопросами")],
                db_default=0,
                default=0,
                verbose_name="Требуется действие",
            ),
        ),
    ]
