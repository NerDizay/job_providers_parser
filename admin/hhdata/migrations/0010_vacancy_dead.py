from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("hhdata", "0009_fix_search_config_id_sequence"),
    ]

    operations = [
        migrations.AddField(
            model_name="vacancy",
            name="dead",
            field=models.BooleanField(default=False, verbose_name="Недоступна"),
        ),
    ]
