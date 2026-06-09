"""Быстрые отклики через HTTP API hh.ru (cookies, без Playwright)."""

from __future__ import annotations

import asyncio

from parser.cookies import load_cookies_from_db
from parser.database import Database
from parser.errors import RunError
from parser.hh_client import HhApplicantClient, resolve_hh_base_url
from parser.logger import Logger
from parser.services.application_result import ApplicationResult
from parser.vacancy_action import NEGOTIATIONS_LIMIT_EXCEEDED, RequiredAction


async def apply_to_vacancies_http(
    vacancy_ids: list[str],
    *,
    db: Database,
    cover_letter: str,
    delay_seconds: float = 1.0,
    fail_fast: bool = False,
) -> ApplicationResult:
    if not vacancy_ids:
        return ApplicationResult()

    cookies = await load_cookies_from_db(db)
    base_url = resolve_hh_base_url(cookies)
    Logger.info(f"HTTP-отклики через {base_url}")

    result = ApplicationResult()
    errors: list[str] = []

    async with HhApplicantClient(base_url=base_url, cookies=cookies) as client:
        for idx, vacancy_id in enumerate(vacancy_ids, 1):
            outcome, message = await _apply_one(
                client,
                vacancy_id,
                db=db,
                cover_letter=cover_letter,
            )

            if outcome == "ok":
                result.ok += 1
                await db.mark_vacancy_responded(vacancy_id)
                Logger.debug(f"[{idx}/{len(vacancy_ids)}] {vacancy_id} ok")
            elif outcome == "skipped":
                result.skipped += 1
                errors.append(message)
                Logger.warning(f"[{idx}/{len(vacancy_ids)}] {message}")
            elif outcome == "limit":
                result.failed += 1
                result.limit_reached = True
                errors.append(message)
                Logger.warning(f"[{idx}/{len(vacancy_ids)}] {message}")
                break
            else:
                result.failed += 1
                errors.append(message)
                Logger.warning(f"[{idx}/{len(vacancy_ids)}] {message}")
                if fail_fast:
                    raise RunError(message)

            if idx < len(vacancy_ids) and delay_seconds > 0:
                await asyncio.sleep(delay_seconds)

    result.errors = errors
    Logger.milestone(
        f"HTTP-отклики: {result.ok} ok, {result.failed} ошибок, "
        f"{result.skipped} пропущено из {len(vacancy_ids)}"
    )
    return result


async def _apply_one(
    client: HhApplicantClient,
    vacancy_id: str,
    *,
    db: Database,
    cover_letter: str,
) -> tuple[str, str]:
    try:
        await client.register_interaction(vacancy_id)
        popup = await client.fetch_popup(vacancy_id)

        if popup is None:
            await db.mark_vacancy_required_action(
                vacancy_id, RequiredAction.QUESTIONS_PAGE
            )
            return "skipped", f"vacancy {vacancy_id}: пропуск (questions_page)"

        if popup.letter_required and not cover_letter.strip():
            return (
                "skipped",
                f"vacancy {vacancy_id}: требуется сопроводительное письмо",
            )

        apply_result = await client.submit_response(
            popup,
            cover_letter=cover_letter,
            confirm_country=not popup.response_allowed,
        )
        if apply_result.success:
            return "ok", ""

        label = apply_result.raw.get("error") or apply_result.raw.get("reason")
        if label == NEGOTIATIONS_LIMIT_EXCEEDED:
            return "limit", f"vacancy {vacancy_id}: {label}"
        if label:
            return "failed", f"vacancy {vacancy_id}: {label}"
        return "failed", f"vacancy {vacancy_id}: отклик не принят"

    except RunError:
        raise
    except Exception as exc:
        return "failed", f"vacancy {vacancy_id}: {exc}"
