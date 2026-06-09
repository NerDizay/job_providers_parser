from django.apps import AppConfig


class HhdataConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "hhdata"
    verbose_name = "HH.ru"

    def ready(self) -> None:
        from . import signals  # noqa: F401
