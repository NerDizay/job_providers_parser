from django.db import models


class Vacancy(models.Model):
    id = models.CharField(primary_key=True, max_length=32)
    title = models.TextField()
    company = models.TextField()
    description = models.TextField()
    url = models.TextField(blank=True, null=True)
    salary = models.TextField(blank=True, null=True)
    responded = models.CharField(max_length=32, blank=True, null=True)
    responded_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField()

    class Meta:
        db_table = "vacancies"
        managed = False
        verbose_name = "Vacancy"
        verbose_name_plural = "Vacancies"


class Cookies(models.Model):
    id = models.IntegerField(primary_key=True)
    value = models.JSONField(default=list)

    class Meta:
        db_table = "cookies"
        managed = False
        verbose_name = "Cookies"
        verbose_name_plural = "Cookies"


class CollectionStats(models.Model):
    id = models.IntegerField(primary_key=True)
    total_found = models.IntegerField(default=0)
    collected = models.IntegerField(default=0)
    pages_parsed = models.IntegerField(default=0)
    updated_at = models.DateTimeField()

    class Meta:
        db_table = "collection_stats"
        managed = False
        verbose_name = "Collection stats"
        verbose_name_plural = "Collection stats"
