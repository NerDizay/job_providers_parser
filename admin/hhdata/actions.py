from datetime import timedelta

from django.contrib import admin, messages
from django.db.models import Q
from django.utils import timezone

from hhdata.blacklist import blacklist_vacancy_queryset
from hhdata.task_dispatch import _run_sync_respond, _run_sync_status, dispatch_task
from parser.settings import STATUS_CHECK_COOLDOWN_HOURS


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

    dispatch_task(
        modeladmin,
        request,
        task_name="respond_to_vacancies",
        task_args=(request.user.pk, vacancy_ids, skipped),
        sync_runner=_run_sync_respond,
        started_message=(
            f"Отклики запущены в фоне ({len(vacancy_ids)} вакансий). "
            "Результат появится в уведомлении."
        ),
    )


@admin.action(description="В чёрный список")
def blacklist_vacancies(modeladmin, request, queryset) -> None:
    updated, already_blacklisted = blacklist_vacancy_queryset(queryset)

    if updated == 0:
        modeladmin.message_user(
            request,
            "Все выбранные вакансии уже в чёрном списке.",
            messages.WARNING,
        )
        return

    message = f"В чёрный список добавлено вакансий: {updated}."
    if already_blacklisted:
        message += f" Уже были в списке: {already_blacklisted}."
    modeladmin.message_user(request, message, messages.SUCCESS)


@admin.action(description="Проверить состояние")
def check_vacancy_status(modeladmin, request, queryset) -> None:
    skipped_dead = queryset.filter(dead=True).count()
    active = queryset.filter(dead=False)
    cutoff = timezone.now() - timedelta(hours=STATUS_CHECK_COOLDOWN_HOURS)
    skipped_recent = active.filter(status_checked_at__gte=cutoff).count()
    pending = active.filter(
        Q(status_checked_at__isnull=True) | Q(status_checked_at__lt=cutoff)
    )
    vacancy_ids = list(pending.values_list("id", flat=True))

    if not vacancy_ids:
        reasons: list[str] = []
        if skipped_recent:
            reasons.append(f"недавно проверены ({skipped_recent})")
        if skipped_dead:
            reasons.append(f"недоступны ({skipped_dead})")
        modeladmin.message_user(
            request,
            "Нечего проверять — все выбранные вакансии "
            + (", ".join(reasons) if reasons else "уже обработаны"),
            messages.WARNING,
        )
        return

    started = (
        f"Проверка состояния запущена в фоне ({len(vacancy_ids)} вакансий). "
        "Результат появится в уведомлении."
    )
    if skipped_recent:
        started += f" Пропущено недавно проверенных: {skipped_recent}."

    dispatch_task(
        modeladmin,
        request,
        task_name="check_vacancy_status",
        task_args=(request.user.pk, vacancy_ids, skipped_dead),
        sync_runner=_run_sync_status,
        started_message=started,
    )
