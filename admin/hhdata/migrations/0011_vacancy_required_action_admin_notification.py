import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("hhdata", "0010_vacancy_dead"),
    ]

    operations = [
        migrations.AddField(
            model_name="vacancy",
            name="required_action",
            field=models.IntegerField(
                choices=[(0, "Нет"), (1, "Страница с вопросами")],
                default=0,
                verbose_name="Требуется действие",
            ),
        ),
        migrations.CreateModel(
            name="AdminNotification",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "level",
                    models.CharField(
                        choices=[
                            ("success", "Успех"),
                            ("warning", "Предупреждение"),
                            ("error", "Ошибка"),
                            ("info", "Информация"),
                        ],
                        default="info",
                        max_length=16,
                        verbose_name="Уровень",
                    ),
                ),
                ("message", models.TextField(verbose_name="Сообщение")),
                ("is_read", models.BooleanField(default=False, verbose_name="Прочитано")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Создано")),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="admin_notifications",
                        to=settings.AUTH_USER_MODEL,
                        verbose_name="Пользователь",
                    ),
                ),
            ],
            options={
                "verbose_name": "Уведомление",
                "verbose_name_plural": "Уведомления",
                "db_table": "admin_notifications",
                "ordering": ("-created_at",),
            },
        ),
    ]
