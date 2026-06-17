"""Чёрный список вакансий (только выбранные записи)."""

from django.db.models import QuerySet

from .models import Vacancy


def blacklist_vacancy_queryset(queryset: QuerySet[Vacancy]) -> tuple[int, int]:
    """
    Помечает выбранные вакансии как в чёрном списке.

    Returns:
        (updated_vacancies, already_blacklisted)
    """
    total = queryset.count()
    pending = queryset.filter(blacklisted=False)
    already_blacklisted = total - pending.count()

    if not pending.exists():
        return 0, already_blacklisted

    updated = pending.update(blacklisted=True)
    return updated, already_blacklisted
