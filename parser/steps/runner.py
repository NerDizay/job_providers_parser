"""Оркестратор прогона парсера hh.ru"""

import asyncio
from datetime import datetime, timezone
from typing import Type

from parser.errors import RunError
from parser.run_report import write_last_run
from parser.settings import LOGS_DIR, ensure_logs_dir
from parser.browser import Browser, PageHumanizer
from parser.database import Database
from parser.steps.context import RunContext, RunOptions
from parser.steps.base import Step
from parser.steps.step_auth import AuthStep
from parser.steps.step_goto_search_page import GotoSearchPageStep
from parser.steps.step_application import ApplicationForPositionStep
from parser.steps.step_summing_up import SummingUpStep
from parser.steps.step_vacancy_collection import VacancyCollectionStep
from parser.logger import Logger, LogLevel, LogWhen, log

STEP_LABELS: dict[Type[Step], str] = {
    AuthStep: "Авторизация",
    GotoSearchPageStep: "Поиск",
    VacancyCollectionStep: "Сбор вакансий",
    ApplicationForPositionStep: "Отклики",
    SummingUpStep: "Итог",
}


class Runner:
    """Запуск парсера hh.ru: setup, шаги, cleanup."""

    def __init__(self, options: RunOptions) -> None:
        self.options = options
        self.ctx: RunContext | None = None

    async def run(self) -> None:
        ensure_logs_dir()
        log_path = Logger.configure(quiet=self.options.quiet, logs_dir=LOGS_DIR)
        started_at = datetime.now(timezone.utc)
        completed = False
        fatal_error: str | None = None

        Logger.milestone("Запуск парсера hh.ru")

        try:
            await self._run_steps()
            completed = True
        except RunError as exc:
            fatal_error = str(exc)
            if self.ctx is not None:
                self.ctx.run_errors.append(fatal_error)
            Logger.error(fatal_error)
            raise
        finally:
            await self._cleanup()
            write_last_run(
                LOGS_DIR / "last_run.json",
                started_at=started_at,
                finished_at=datetime.now(timezone.utc),
                status="success" if completed else "failed",
                log_file=log_path,
                ctx=self.ctx,
                fatal_error=fatal_error,
            )
            Logger.milestone(f"Лог: {log_path}")
            Logger.milestone(f"Отчёт: {LOGS_DIR / 'last_run.json'}")
            if completed:
                Logger.info("Браузер будет открыт ещё 3 секунды...")
                await asyncio.sleep(3)
            Logger.close()

    async def _run_steps(self) -> None:
        self.ctx = await self._setup()

        for step in self._build_steps():
            await self._run_step(step)
            await asyncio.sleep(0.5)

    @log(LogLevel.INFO, "Запуск браузера...")
    async def _setup(self) -> RunContext:
        """Инициализирует браузер, БД и контекст прогона."""
        opts = self.options

        browser = await Browser.start(headless=opts.headless, logs_dir=LOGS_DIR)
        page = browser.page
        db = await self._connect_database()
        page_humanizer = PageHumanizer(profile=opts.profile, logs_dir=LOGS_DIR)

        return RunContext(
            options=opts,
            browser=browser,
            page=page,
            db=db,
            page_humanizer=page_humanizer,
        )

    def _build_steps(self) -> list[Step]:
        """Registry шагов прогона."""
        if self.ctx is None:
            raise RuntimeError("Runner is not initialized")

        ctx = self.ctx
        steps: list[Step] = [
            AuthStep(ctx),
            GotoSearchPageStep(ctx),
            VacancyCollectionStep(ctx),
        ]
        if self.options.do_clicks:
            steps.append(ApplicationForPositionStep(ctx))
        steps.append(SummingUpStep(ctx))
        return steps

    @log(LogLevel.INFO, "Подключение к PostgreSQL...")
    @log(LogLevel.SUCCESS, "Подключено к PostgreSQL", when=LogWhen.AFTER)
    async def _connect_database(self) -> Database:
        db = Database.create()
        await db.connect()
        return db

    async def _run_step(self, step: Step) -> None:
        if self.ctx is None:
            raise RuntimeError("Runner is not initialized")
        label = STEP_LABELS.get(type(step), step.__class__.__name__)
        Logger.milestone(f"→ {label}")
        await step.run()

    @log(LogLevel.INFO, "Завершение работы...")
    @log(LogLevel.SUCCESS, "Готово!", when=LogWhen.AFTER)
    async def _cleanup(self) -> None:
        if self.ctx is None:
            return

        await self.ctx.db.close()
        await self.ctx.browser.close()
