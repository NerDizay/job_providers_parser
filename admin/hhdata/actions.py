import asyncio

from django.contrib import admin, messages

from parser.errors import BrowserClosedError, RunError
from parser.services.application import apply_to_vacancies


@admin.action(description="Откликнуться")
def respond_to_vacancies(modeladmin, request, queryset) -> None:
    pending = queryset.exclude(responded="responded")
    skipped = queryset.count() - pending.count()
    vacancy_ids = list(pending.values_list("id", flat=True))

    if not vacancy_ids:
        modeladmin.message_user(
            request,
            "Нет вакансий для отклика — у всех выбранных уже есть отклик.",
            messages.WARNING,
        )
        return

    try:
        result = asyncio.run(
            apply_to_vacancies(vacancy_ids, use_cookies=True, mode="http")
        )
    except (RunError, BrowserClosedError) as exc:
        modeladmin.message_user(request, str(exc), messages.ERROR)
        return

    if result.cancelled:
        parts = [
            f"Браузер закрыт. Успешно: {result.ok}, ошибок: {result.failed}",
        ]
        if result.skipped:
            parts.append(f"пропущено: {result.skipped}")
        if skipped:
            parts.append(f"уже отклик: {skipped}")
        modeladmin.message_user(request, ". ".join(parts), messages.WARNING)
        return

    parts = [f"Успешно: {result.ok}, ошибок: {result.failed}"]
    if result.skipped:
        parts.append(f"пропущено: {result.skipped}")
    if skipped:
        parts.append(f"пропущено (уже отклик): {skipped}")
    if result.errors:
        parts.append(result.errors[0])
        if len(result.errors) > 1:
            parts.append(f"(+{len(result.errors) - 1} ошибок)")

    level = messages.SUCCESS if result.failed == 0 else messages.WARNING
    modeladmin.message_user(request, ". ".join(parts), level)
