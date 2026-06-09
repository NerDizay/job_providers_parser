"""Фоновые задачи Celery для действий админки."""

from __future__ import annotations

try:
    from celery import shared_task

    CELERY_AVAILABLE = True
except ImportError:
    CELERY_AVAILABLE = False

    def shared_task(*args, **kwargs):  # type: ignore[misc]
        def decorator(func):
            return func

        return decorator

from hhdata.models import AdminNotification
from hhdata.notifications import notify_user
from hhdata.task_dispatch import _run_sync_respond, _run_sync_status


@shared_task
def respond_to_vacancies_task(
    user_id: int,
    vacancy_ids: list[str],
    skipped: int = 0,
) -> None:
    try:
        level, message = _run_sync_respond(user_id, vacancy_ids, skipped)
        notify_user(user_id, level, message)
    except Exception as exc:
        notify_user(
            user_id,
            AdminNotification.Level.ERROR,
            f"Ошибка фонового отклика: {exc}",
        )
        raise


@shared_task
def check_vacancy_status_task(
    user_id: int,
    vacancy_ids: list[str],
    skipped_dead: int = 0,
) -> None:
    try:
        level, message = _run_sync_status(user_id, vacancy_ids, skipped_dead)
        notify_user(user_id, level, message)
    except Exception as exc:
        notify_user(
            user_id,
            AdminNotification.Level.ERROR,
            f"Ошибка фоновой проверки: {exc}",
        )
        raise


_TASKS = {
    "respond_to_vacancies": respond_to_vacancies_task,
    "check_vacancy_status": check_vacancy_status_task,
}


def get_task(name: str):
    return _TASKS[name]
