from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("hhdata", "0011_vacancy_required_action_admin_notification"),
    ]

    operations = [
        migrations.AddField(
            model_name="vacancy",
            name="status_checked_at",
            field=models.DateTimeField(
                blank=True,
                null=True,
                verbose_name="Проверка состояния",
            ),
        ),
    ]
