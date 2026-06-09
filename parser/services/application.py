"""Отклик на вакансии вне полного прогона парсера (админка, CLI)."""

from typing import Literal, Optional

from parser.browser import Browser, PageHumanizer, ProfileType
from parser.cookies import load_cookies_from_db
from parser.database import Database
from parser.errors import BrowserClosedError, RunError
from parser.logger import Logger
from parser.services.application_result import ApplicationResult
from parser.settings import (
    APPLICATION_HTTP_DELAY,
    APPLICATION_MODE,
    BROWSER_HEADLESS,
    DESCRIPTION_COLLECTION,
    HH_BASE_URL,
    HUMANIZER_PROFILE,
    LOGS_DIR,
    ensure_logs_dir,
)
from parser.steps.context import ApplicationErrorStrategy, DescriptionCollectionStrategy, RunContext, RunOptions
from parser.steps.step_application import ApplicationForPositionStep

ApplicationMode = Literal["http", "browser"]


async def apply_to_vacancies(
    vacancy_ids: list[str],
    *,
    headless: Optional[bool] = None,
    profile: Optional[ProfileType] = None,
    use_cookies: bool = True,
    mode: Optional[ApplicationMode] = None,
) -> ApplicationResult:
    if not vacancy_ids:
        return ApplicationResult()

    ensure_logs_dir()
    Logger.configure(quiet=True, logs_dir=LOGS_DIR)

    resolved_mode = (mode or APPLICATION_MODE).lower()
    if resolved_mode not in ("http", "browser"):
        raise RunError(f"Неизвестный APPLICATION_MODE: {resolved_mode}")

    db = Database.create()
    await db.connect()

    try:
        if resolved_mode == "http":
            from parser.services.http_application import apply_to_vacancies_http

            cover_letter = await db.get_cover_letter_for_vacancies(vacancy_ids)
            return await apply_to_vacancies_http(
                vacancy_ids,
                db=db,
                cover_letter=cover_letter,
                delay_seconds=APPLICATION_HTTP_DELAY,
            )

        return await _apply_to_vacancies_browser(
            vacancy_ids,
            db=db,
            headless=headless,
            profile=profile,
            use_cookies=use_cookies,
        )
    finally:
        await db.close()
        Logger.close()


async def _apply_to_vacancies_browser(
    vacancy_ids: list[str],
    *,
    db: Database,
    headless: Optional[bool],
    profile: Optional[ProfileType],
    use_cookies: bool,
) -> ApplicationResult:
    ensure_logs_dir()
    Logger.configure(quiet=True, logs_dir=LOGS_DIR)

    browser: Browser | None = None
    ctx: RunContext | None = None

    try:
        resolved_headless = BROWSER_HEADLESS if headless is None else headless
        browser = await Browser.start(headless=resolved_headless, logs_dir=LOGS_DIR)
        page = browser.page

        if use_cookies:
            cookies = await load_cookies_from_db(db)
            await browser.add_cookies(cookies)

        options = RunOptions(
            max_pages=1,
            headless=resolved_headless,
            profile=profile or HUMANIZER_PROFILE,
            use_cookies=use_cookies,
            do_clicks=True,
            application_error_strategy=ApplicationErrorStrategy.CONTINUE,
            description_collection=DescriptionCollectionStrategy(DESCRIPTION_COLLECTION),
            quiet=True,
        )
        page_humanizer = PageHumanizer(profile=options.profile, logs_dir=LOGS_DIR)
        ctx = RunContext(
            options=options,
            browser=browser,
            page=page,
            db=db,
            page_humanizer=page_humanizer,
        )

        await page_humanizer.navigate(page, url=HH_BASE_URL, save_name="session_start")

        step = ApplicationForPositionStep(ctx)
        await step.apply_list(vacancy_ids)

        return ApplicationResult(
            ok=ctx.applications_ok,
            failed=ctx.applications_failed,
            skipped=ctx.applications_skipped,
            errors=list(ctx.run_errors),
        )
    except BrowserClosedError as exc:
        if ctx is None:
            raise RunError(str(exc)) from exc
        return ApplicationResult(
            ok=ctx.applications_ok,
            failed=ctx.applications_failed,
            skipped=ctx.applications_skipped,
            cancelled=True,
            errors=[str(exc), *ctx.run_errors],
        )
    finally:
        if browser is not None:
            await browser.close()
