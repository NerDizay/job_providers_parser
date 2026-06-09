from django.conf import settings
from django.db import models

from parser.search import DEFAULT_EXCLUDED_TEXT, DEFAULT_COVER_LETTER, Experience


class JobProvider(models.Model):
    name = models.CharField("Название", max_length=128, unique=True)
    url = models.URLField("Сайт", blank=True)
    description = models.TextField("Описание", blank=True)

    class Meta:
        db_table = "job_providers"
        verbose_name = "Job-провайдер"
        verbose_name_plural = "Job-провайдеры"
        ordering = ("name",)

    def __str__(self) -> str:
        return self.name


class Company(models.Model):
    name = models.CharField("Название", max_length=512)
    description = models.TextField("Описание", blank=True)
    created_at = models.DateTimeField("Создано", auto_now_add=True)

    class Meta:
        db_table = "companies"
        verbose_name = "Компания"
        verbose_name_plural = "Компании"
        ordering = ("name",)

    def __str__(self) -> str:
        return self.name


class CompanySite(models.Model):
    company = models.ForeignKey(
        Company,
        on_delete=models.CASCADE,
        related_name="sites",
        verbose_name="Компания",
    )
    url = models.URLField("Сайт")

    class Meta:
        db_table = "company_sites"
        verbose_name = "Сайт компании"
        verbose_name_plural = "Сайты компаний"

    def __str__(self) -> str:
        return self.url


class BlacklistedCompany(models.Model):
    name = models.CharField("Название", max_length=512, unique=True)
    created_at = models.DateTimeField("Добавлено", auto_now_add=True)

    class Meta:
        db_table = "blacklisted_companies"
        verbose_name = "Компания в чёрном списке"
        verbose_name_plural = "Компании в чёрном списке"
        ordering = ("name",)

    def __str__(self) -> str:
        return self.name


HEADHUNTER_PROVIDER_NAME = "HeadHunter"


class EmployerResponse(models.IntegerChoices):
    UNKNOWN = 0, "Не указано"
    INVITED = 1, "Приглашение"
    REJECTED = 2, "Отказ"


class RequiredAction(models.IntegerChoices):
    NONE = 0, "Нет"
    QUESTIONS_PAGE = 1, "Страница с вопросами"


class Vacancy(models.Model):
    id = models.CharField("ID", primary_key=True, max_length=32)
    title = models.TextField("Название")
    company = models.TextField("Компания", default="")
    description = models.TextField("Описание", default="")
    url = models.TextField("Ссылка", blank=True, null=True)
    salary = models.TextField("Зарплата", blank=True, null=True)
    responded = models.CharField("Отклик", max_length=32, blank=True, null=True)
    responded_at = models.DateTimeField("Дата отклика", blank=True, null=True)
    status_checked_at = models.DateTimeField(
        "Проверка состояния",
        blank=True,
        null=True,
    )
    employer_response = models.IntegerField(
        "Пригл./Отказ",
        choices=EmployerResponse.choices,
        default=EmployerResponse.UNKNOWN,
    )
    blacklisted = models.BooleanField("В чёрном списке", default=False)
    dead = models.BooleanField("Недоступна", default=False)
    required_action = models.IntegerField(
        "Требуется действие",
        choices=RequiredAction.choices,
        default=RequiredAction.NONE,
    )
    job_provider = models.ForeignKey(
        JobProvider,
        on_delete=models.PROTECT,
        related_name="vacancies",
        verbose_name="Job-провайдер",
    )
    created_at = models.DateTimeField("Создано", auto_now_add=True)
    search_configs = models.ManyToManyField(
        "SearchConfig",
        related_name="vacancies",
        blank=True,
        verbose_name="Настройки поиска",
    )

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
    collected = models.IntegerField("Обработано", default=0)
    pages_parsed = models.IntegerField("Страниц", default=0)
    updated_at = models.DateTimeField("Обновлено", auto_now=True)

    class Meta:
        db_table = "collection_stats"
        verbose_name = "Статистика"
        verbose_name_plural = "Статистика"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(id=1),
                name="single_stats_row",
            ),
        ]

    def __str__(self) -> str:
        return f"Обработано: {self.collected} из {self.total_found}"


class SearchConfig(models.Model):
    class Source(models.TextChoices):
        SEARCH = "search", "Поиск по запросу"
        RECOMMENDATIONS = "recommendations", "Подборка под резюме"

    alias = models.CharField("Алиас", max_length=128, blank=True)
    source = models.CharField(
        "Источник",
        max_length=32,
        choices=Source.choices,
        default=Source.SEARCH,
    )
    is_active = models.BooleanField("Активная", default=False)
    text = models.TextField("Запрос", default="Python")
    excluded_text = models.TextField("Исключить", default=DEFAULT_EXCLUDED_TEXT, blank=True)
    salary = models.CharField("Зарплата от", max_length=32, blank=True, null=True)
    experience = models.CharField(
        "Опыт",
        max_length=256,
        default=Experience.BETWEEN_3_AND_6.value,
        help_text="Значения через запятую: noExperience, between1And3, between3And6, moreThan6",
    )
    search_fields = models.CharField(
        "Искать в",
        max_length=256,
        default="name,company_name,description",
        help_text="Поля через запятую: name, company_name, description",
    )
    cover_letter = models.TextField(
        "Сопроводительное",
        default=DEFAULT_COVER_LETTER,
    )

    class Meta:
        db_table = "search_config"
        verbose_name = "Настройки поиска"
        verbose_name_plural = "Настройки поиска"
        constraints = [
            models.UniqueConstraint(
                fields=("source",),
                condition=models.Q(source="recommendations"),
                name="unique_recommendations_search_config",
            ),
        ]

    def __str__(self) -> str:
        if self.alias:
            return self.alias
        if self.source == self.Source.RECOMMENDATIONS:
            return "Подборка под резюме"
        return f"Поиск #{self.pk}"

    def save(self, *args, **kwargs) -> None:
        if self.source == self.Source.RECOMMENDATIONS:
            self.is_active = False
        super().save(*args, **kwargs)
        if self.is_active and self.source == self.Source.SEARCH:
            SearchConfig.objects.filter(
                is_active=True,
                source=self.Source.SEARCH,
            ).exclude(pk=self.pk).update(is_active=False)

    @property
    def display_name(self) -> str:
        return str(self)


class AdminNotification(models.Model):
    class Level(models.TextChoices):
        SUCCESS = "success", "Успех"
        WARNING = "warning", "Предупреждение"
        ERROR = "error", "Ошибка"
        INFO = "info", "Информация"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="admin_notifications",
        verbose_name="Пользователь",
    )
    level = models.CharField(
        "Уровень",
        max_length=16,
        choices=Level.choices,
        default=Level.INFO,
    )
    message = models.TextField("Сообщение")
    is_read = models.BooleanField("Прочитано", default=False)
    created_at = models.DateTimeField("Создано", auto_now_add=True)

    class Meta:
        db_table = "admin_notifications"
        verbose_name = "Уведомление"
        verbose_name_plural = "Уведомления"
        ordering = ("-created_at",)

    def __str__(self) -> str:
        return f"{self.get_level_display()}: {self.message[:60]}"
