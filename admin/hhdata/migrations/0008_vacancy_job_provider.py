from django.db import migrations, models
import django.db.models.deletion


HEADHUNTER_NAME = "HeadHunter"


def assign_headhunter_provider(apps, schema_editor) -> None:
    Vacancy = apps.get_model("hhdata", "Vacancy")
    JobProvider = apps.get_model("hhdata", "JobProvider")
    provider = JobProvider.objects.filter(name=HEADHUNTER_NAME).first()
    if provider is None:
        return
    Vacancy.objects.filter(job_provider__isnull=True).update(job_provider=provider)


class Migration(migrations.Migration):

    dependencies = [
        ("hhdata", "0007_employer_response"),
    ]

    operations = [
        migrations.AlterModelOptions(
            name="collectionstats",
            options={
                "verbose_name": "Статистика",
                "verbose_name_plural": "Статистика",
            },
        ),
        migrations.AddField(
            model_name="vacancy",
            name="job_provider",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="vacancies",
                to="hhdata.jobprovider",
                verbose_name="Job-провайдер",
            ),
        ),
        migrations.RunPython(assign_headhunter_provider, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="vacancy",
            name="job_provider",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="vacancies",
                to="hhdata.jobprovider",
                verbose_name="Job-провайдер",
            ),
        ),
    ]
