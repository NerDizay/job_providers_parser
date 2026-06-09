"""Запуск задач в Celery или синхронно, если Celery недоступен."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Any

from django.contrib import messages

from hhdata.models import AdminNotification
from hhdata.notifications import notify_user
from parser.errors import BrowserClosedError, RunError
from parser.services.application import apply_to_vacancies
from parser.services.vacancy_status_check import check_vacancy_statuses
from parser.settings import APPLICATION_HTTP_DELAY, STATUS_CHECK_COOLDOWN_HOURS


def _format_apply_message(result, skipped: int = 0) -> tuple[str, str]:
    parts = [f"Успешно: {result.ok}, ошибок: {result.failed}"]
    if result.skipped:
        parts.append(f"пропущено: {result.skipped}")
    if skipped:
        parts.append(f"пропущено (уже отклик): {skipped}")
    if result.limit_reached:
        parts.append("достигнут лимит откликов HH — остановлено")
    if result.errors:
        parts.append(result.errors[0])
        if len(result.errors) > 1:
            parts.append(f"(+{len(result.errors) - 1} ошибок)")

    if result.cancelled:
        level = AdminNotification.Level.WARNING
    elif result.failed == 0:
        level = AdminNotification.Level.SUCCESS
    else:
        level = AdminNotification.Level.WARNING
    return level, ". ".join(parts)


def _format_status_message(result, skipped_dead: int = 0) -> tuple[str, str]:
    parts = [
        f"Проверено: {result.checked}",
        f"обновлено: {result.updated}",
        f"без изменений: {result.unchanged}",
    ]
    if result.invited:
        parts.append(f"приглашений: {result.invited}")
    if result.rejected:
        parts.append(f"отказов: {result.rejected}")
    if result.dead:
        parts.append(f"помечено недоступными: {result.dead}")
    if result.checked:
        parts.append(
            f"записано время проверки ({STATUS_CHECK_COOLDOWN_HOURS} ч): {result.checked}"
        )
    if skipped_dead or result.skipped_dead:
        parts.append(f"пропущено dead: {skipped_dead + result.skipped_dead}")
    if result.skipped_recent:
        parts.append(f"пропущено (недавно проверены): {result.skipped_recent}")
    if result.failed:
        parts.append(f"ошибок: {result.failed}")
    if result.errors:
        parts.append(result.errors[0])
        if len(result.errors) > 1:
            parts.append(f"(+{len(result.errors) - 1} ошибок)")
    if result.captcha_resolve_count:
        parts.append(f"капча решена {result.captcha_resolve_count} раз, проверка продолжена")
    elif result.captcha_resolved:
        parts.append("капча решена, проверка продолжена")
    if result.aborted and result.abort_message:
        parts.append(result.abort_message)

    if result.aborted:
        level = AdminNotification.Level.ERROR
    elif result.failed == 0:
        level = AdminNotification.Level.SUCCESS
    else:
        level = AdminNotification.Level.WARNING
    return level, ". ".join(parts)


def _django_level(level: str) -> int:
    mapping = {
        AdminNotification.Level.SUCCESS: messages.SUCCESS,
        AdminNotification.Level.WARNING: messages.WARNING,
        AdminNotification.Level.ERROR: messages.ERROR,
        AdminNotification.Level.INFO: messages.INFO,
    }
    return mapping.get(level, messages.INFO)


def _run_sync_respond(user_id: int, vacancy_ids: list[str], skipped: int) -> tuple[str, str]:
    try:
        result = asyncio.run(
            apply_to_vacancies(vacancy_ids, use_cookies=True, mode="http")
        )
    except (RunError, BrowserClosedError) as exc:
        return AdminNotification.Level.ERROR, str(exc)
    return _format_apply_message(result, skipped=skipped)


def _run_sync_status(
    user_id: int,
    vacancy_ids: list[str],
    skipped_dead: int,
) -> tuple[str, str]:
    try:
        result = asyncio.run(
            check_vacancy_statuses(
                vacancy_ids,
                delay_seconds=APPLICATION_HTTP_DELAY,
            )
        )
    except RunError as exc:
        return AdminNotification.Level.ERROR, str(exc)
    return _format_status_message(result, skipped_dead=skipped_dead)


def _celery_worker_available() -> bool:
    try:
        from hhdata.tasks import CELERY_AVAILABLE

        if not CELERY_AVAILABLE:
            return False

        from admin_site.celery import app

        inspector = app.control.inspect(timeout=1.0)
        return bool(inspector.ping())
    except Exception:
        return False


def dispatch_task(
    modeladmin,
    request,
    *,
    task_name: str,
    task_args: tuple[Any, ...],
    sync_runner: Callable[..., tuple[str, str]],
    started_message: str,
) -> None:
    use_celery = False
    try:
        from hhdata.tasks import CELERY_AVAILABLE, get_task

        if CELERY_AVAILABLE and _celery_worker_available():
            task = get_task(task_name)
            task.delay(*task_args)
            use_celery = True
    except ImportError:
        use_celery = False

    if use_celery:
        modeladmin.message_user(request, started_message, messages.INFO)
        return

    level, message = sync_runner(*task_args)
    notify_user(request.user.pk, level, message)
    modeladmin.message_user(request, message, _django_level(level))
