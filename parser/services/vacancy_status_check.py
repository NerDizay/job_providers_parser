"""Проверка статуса отклика (приглашение / отказ) через HTTP и cookies."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

from parser.cookies import load_cookies_from_db
from parser.database import Database
from parser.errors import (
    CaptchaRedirectError,
    RunError,
    UnknownRedirectError,
    VacancyUnavailableError,
)
from parser.hh_client import HhApplicantClient, resolve_hh_base_url
from parser.logger import Logger
from parser.services.captcha_browser import resolve_captcha_via_browser
from parser.services.status_check_result import StatusCheckResult, VacancyStatusUpdate
from parser.settings import STATUS_CHECK_COOLDOWN_HOURS
from parser.vacancy_status import (
    EmployerResponseStatus,
    parse_employer_response_from_html,
    parse_negotiation_state_from_html,
)

STATUS_CHECK_CHUNK_SIZE = 25
MAX_CAPTCHA_FAILURES = 3


@dataclass
class _SingleCheckResult:
    vacancy_id: str
    previous_status: int
    status: int | None = None
    last_state: str | None = None
    dead: bool = False
    failed: bool = False
    error: str | None = None


@dataclass
class _ChunkProcessResult:
    response_updates: dict[str, int]
    dead_ids: list[str]
    checked_ids: list[str]
    captcha_url: str | None = None
    abort_message: str = ""


async def check_vacancy_statuses(
    vacancy_ids: list[str],
    *,
    db: Database | None = None,
    delay_seconds: float = 0.0,
    chunk_size: int = STATUS_CHECK_CHUNK_SIZE,
) -> StatusCheckResult:
    if not vacancy_ids:
        return StatusCheckResult()

    own_db = db is None
    if own_db:
        db = Database.create()
        await db.connect()

    result = StatusCheckResult()
    errors: list[str] = []

    try:
        active_ids, dead_ids = await db.partition_vacancy_ids_by_dead(vacancy_ids)
        result.skipped_dead = len(dead_ids)
        if result.skipped_dead:
            Logger.info(f"Пропущено недоступных вакансий: {result.skipped_dead}")
        if not active_ids:
            return result

        to_check_ids, recent_ids = await db.partition_vacancy_ids_by_recent_status_check(
            active_ids,
            cooldown_hours=STATUS_CHECK_COOLDOWN_HOURS,
        )
        result.skipped_recent = len(recent_ids)
        if result.skipped_recent:
            Logger.info(
                f"Пропущено недавно проверенных вакансий "
                f"(< {STATUS_CHECK_COOLDOWN_HOURS} ч): {result.skipped_recent}"
            )
        if not to_check_ids:
            return result

        remaining_ids = list(to_check_ids)
        captcha_failures = 0

        Logger.info(
            f"Проверка статусов ({len(remaining_ids)} вакансий, чанки по {chunk_size})"
        )

        while remaining_ids:
            cookies = await load_cookies_from_db(db)
            base_url = resolve_hh_base_url(cookies)
            captcha_url: str | None = None

            async with HhApplicantClient(base_url=base_url, cookies=cookies) as client:
                Logger.info(f"Проверка статусов через {base_url}")
                offset = 0
                while offset < len(remaining_ids):
                    chunk = remaining_ids[offset : offset + chunk_size]
                    previous_map = await db.get_vacancy_employer_responses(chunk)
                    outcomes = await asyncio.gather(
                        *[
                            _check_single_vacancy(
                                client,
                                vacancy_id,
                                previous_map.get(vacancy_id, 0),
                            )
                            for vacancy_id in chunk
                        ],
                        return_exceptions=True,
                    )

                    chunk_result = _collect_chunk_results(outcomes, result, errors)
                    await _apply_chunk(db, chunk_result)

                    if chunk_result.captcha_url:
                        captcha_url = chunk_result.captcha_url
                        unchecked = [
                            vacancy_id
                            for vacancy_id in chunk
                            if vacancy_id not in chunk_result.checked_ids
                        ]
                        remaining_ids = unchecked + remaining_ids[offset + chunk_size :]
                        break

                    if chunk_result.abort_message:
                        result.aborted = True
                        result.abort_message = chunk_result.abort_message
                        Logger.warning(chunk_result.abort_message)
                        remaining_ids = []
                        break

                    offset += chunk_size
                    if delay_seconds > 0 and offset < len(remaining_ids):
                        await asyncio.sleep(delay_seconds)
                else:
                    remaining_ids = []

            if captcha_url:
                Logger.warning(f"Капча при проверке, открываем браузер: {captcha_url}")
                if not await resolve_captcha_via_browser(captcha_url, db=db):
                    captcha_failures += 1
                    if captcha_failures >= MAX_CAPTCHA_FAILURES:
                        result.aborted = True
                        result.abort_message = (
                            f"Капча не решена {MAX_CAPTCHA_FAILURES} раза подряд"
                        )
                    else:
                        result.aborted = True
                        result.abort_message = "Капча не решена"
                    Logger.warning(result.abort_message)
                    break

                captcha_failures = 0
                result.captcha_resolved = True
                result.captcha_resolve_count += 1
                Logger.info(
                    f"Продолжаем проверку после капчи "
                    f"({len(remaining_ids)} вакансий осталось)"
                )
                continue

            break
    finally:
        if own_db and db is not None:
            await db.close()

    result.errors = errors
    captcha_note = ""
    if result.captcha_resolve_count:
        captcha_note = f", капча решена {result.captcha_resolve_count} раз"
    elif result.captcha_resolved:
        captcha_note = ", капча решена"
    Logger.milestone(
        f"Проверка статусов: обновлено {result.updated}, "
        f"без изменений {result.unchanged}, недоступных {result.dead}, "
        f"пропущено dead {result.skipped_dead}, "
        f"недавно проверены {result.skipped_recent}, ошибок {result.failed} "
        f"из {len(vacancy_ids)}"
        + captcha_note
        + (f", прервано: {result.abort_message}" if result.aborted else "")
    )
    return result


async def _apply_chunk(db: Database, chunk_result: _ChunkProcessResult) -> None:
    await db.apply_status_check_chunk(
        response_updates=chunk_result.response_updates,
        dead_ids=chunk_result.dead_ids,
        checked_ids=chunk_result.checked_ids,
    )
    if chunk_result.checked_ids:
        Logger.info(
            f"Сохранено время проверки для {len(chunk_result.checked_ids)} вакансий"
        )


def _collect_chunk_results(
    outcomes: list[_SingleCheckResult | BaseException],
    result: StatusCheckResult,
    errors: list[str],
) -> _ChunkProcessResult:
    response_updates: dict[str, int] = {}
    dead_ids: list[str] = []
    checked_ids: list[str] = []
    captcha_url: str | None = None
    abort_message = ""

    for outcome in outcomes:
        if isinstance(outcome, CaptchaRedirectError):
            abort_message = abort_message or str(outcome)
            captcha_url = captcha_url or outcome.redirect_url
            continue
        if isinstance(outcome, UnknownRedirectError | RunError):
            abort_message = abort_message or str(outcome)
            continue
        if isinstance(outcome, Exception):
            abort_message = abort_message or str(outcome)
            continue

        result.checked += 1
        if outcome.dead:
            result.dead += 1
            dead_ids.append(outcome.vacancy_id)
            checked_ids.append(outcome.vacancy_id)
            Logger.warning(f"vacancy {outcome.vacancy_id}: недоступна")
            continue
        if outcome.failed:
            result.failed += 1
            message = outcome.error or f"vacancy {outcome.vacancy_id}: ошибка"
            errors.append(message)
            Logger.warning(message)
            continue

        checked_ids.append(outcome.vacancy_id)

        assert outcome.status is not None
        update = VacancyStatusUpdate(
            vacancy_id=outcome.vacancy_id,
            status=outcome.status,
            last_state=outcome.last_state,
            previous_status=outcome.previous_status,
        )
        result.updates.append(update)

        if outcome.status == outcome.previous_status:
            result.unchanged += 1
        else:
            response_updates[outcome.vacancy_id] = outcome.status
            result.updated += 1

        if outcome.status == EmployerResponseStatus.INVITED:
            result.invited += 1
        elif outcome.status == EmployerResponseStatus.REJECTED:
            result.rejected += 1

        Logger.debug(
            f"vacancy {outcome.vacancy_id}: "
            f"lastState={outcome.last_state or '—'} -> {outcome.status}"
        )

    return _ChunkProcessResult(
        response_updates=response_updates,
        dead_ids=dead_ids,
        checked_ids=checked_ids,
        captcha_url=captcha_url,
        abort_message=abort_message,
    )


async def _check_single_vacancy(
    client: HhApplicantClient,
    vacancy_id: str,
    previous_status: int,
) -> _SingleCheckResult:
    try:
        html = await client.fetch_vacancy_page(vacancy_id)
        last_state = parse_negotiation_state_from_html(html, vacancy_id)
        status = parse_employer_response_from_html(html, vacancy_id)
        return _SingleCheckResult(
            vacancy_id=vacancy_id,
            previous_status=previous_status,
            status=status,
            last_state=last_state,
        )
    except VacancyUnavailableError:
        return _SingleCheckResult(
            vacancy_id=vacancy_id,
            previous_status=previous_status,
            dead=True,
        )
    except (CaptchaRedirectError, UnknownRedirectError, RunError) as exc:
        return exc
    except Exception as exc:
        return _SingleCheckResult(
            vacancy_id=vacancy_id,
            previous_status=previous_status,
            failed=True,
            error=f"vacancy {vacancy_id}: {exc}",
        )
