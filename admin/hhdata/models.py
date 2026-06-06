from django.db import models


class Vacancy(models.Model):
    id = models.CharField("ID", primary_key=True, max_length=32)
    title = models.TextField("Название")
    company = models.TextField("Компания", default="")
    description = models.TextField("Описание", default="")
    url = models.TextField("Ссылка", blank=True, null=True)
    salary = models.TextField("Зарплата", blank=True, null=True)
    responded = models.CharField("Отклик", max_length=32, blank=True, null=True)
    responded_at = models.DateTimeField("Дата отклика", blank=True, null=True)
    created_at = models.DateTimeField("Создано", auto_now_add=True)

    class Meta:
        db_table = "vacancies"
        verbose_name = "Вакансия"
        verbose_name_plural = "Вакансии"

    def __str__(self) -> str:
        return f"{self.title} ({self.id})"


class Cookies(models.Model):
    id = models.IntegerField(primary_key=True, default=1)
    value = models.JSONField(default=list, blank=True)

    class Meta:
        db_table = "cookies"
        verbose_name = "Cookies"
        verbose_name_plural = "Cookies"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(id=1),
                name="single_cookies_row",
            ),
        ]

    def __str__(self) -> str:
        return f"Cookies #{self.id}"


class CollectionStats(models.Model):
    id = models.IntegerField(primary_key=True, default=1)
    total_found = models.IntegerField("Найдено", default=0)
    collected = models.IntegerField("Собрано", default=0)
    pages_parsed = models.IntegerField("Страниц", default=0)
    updated_at = models.DateTimeField("Обновлено", auto_now=True)

    class Meta:
        db_table = "collection_stats"
        verbose_name = "Статистика сбора"
        verbose_name_plural = "Статистика сбора"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(id=1),
                name="single_stats_row",
            ),
        ]

    def __str__(self) -> str:
        return f"Сбор: {self.collected} из {self.total_found}"
