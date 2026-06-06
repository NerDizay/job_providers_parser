"""Шаг: автоматические отклики на вакансии"""

import re
from typing import List

from playwright.async_api import Page

from parser.browser import (
    ApplicationDialogs,
    DelayType,
    VacancyPageSelectors,
    resolve_captcha_if_present,
)
from parser.errors import NavigationError, RunError
from parser.logger import Logger
from parser.settings import DEFAULT_COVER_LETTER
from parser.steps.base import Step
from parser.steps.context import ApplicationErrorStrategy


class ApplicationForPositionStep(Step):
    async def run(self) -> None:
        if not await resolve_captcha_if_present(self.ctx.page):
            raise RunError("Капча не решена")

        if not self.ctx.vacancy_ids:
            Logger.info("Нет вакансий для отклика")
            return

        dialogs = ApplicationDialogs(self.ctx.page_humanizer)
        await self._respond(self.ctx.page, self.ctx.vacancy_ids, dialogs)

        if self.ctx.options.application_error_strategy != ApplicationErrorStrategy.CONTINUE:
            return

        if self.ctx.applications_ok == 0 and self.ctx.applications_failed > 0:
            raise RunError(
                f"Все отклики завершились ошибкой ({self.ctx.applications_failed})"
            )

        if self.ctx.applications_failed > 0:
            raise RunError(
                f"Частичные ошибки откликов: {self.ctx.applications_failed} "
                f"из {self.ctx.applications_total}"
            )

    async def _respond(
        self,
        page: Page,
        vacancy_ids: List[str],
        dialogs: ApplicationDialogs,
    ) -> None:
        self.ctx.applications_total = len(vacancy_ids)
        self.ctx.applications_ok = 0
        self.ctx.applications_failed = 0
        strategy = self.ctx.options.application_error_strategy

        delay_ms = self.ctx.page_humanizer.get_delay(DelayType.BETWEEN_VACANCIES)
        Logger.milestone(f"Отклики: {len(vacancy_ids)} вакансий, стратегия {strategy.value}")
        Logger.debug(
            f"Задержка между вакансиями: ~{delay_ms / 1000:.1f} сек "
            f"(профиль: {self.ctx.page_humanizer.profile})"
        )

        for idx, vacancy_id in enumerate(vacancy_ids, 1):
            success = await self._process_vacancy(page, vacancy_id, dialogs)

            if success:
                self.ctx.applications_ok += 1
                Logger.debug(f"[{idx}/{len(vacancy_ids)}] {vacancy_id} ok")
                await self.ctx.db.mark_vacancy_responded(vacancy_id)
            else:
                self.ctx.applications_failed += 1
                last_error = self.ctx.run_errors[-1] if self.ctx.run_errors else vacancy_id
                Logger.warning(f"[{idx}/{len(vacancy_ids)}] {last_error}")
                if strategy == ApplicationErrorStrategy.FAIL_FAST:
                    raise RunError(f"Отклик не выполнен для вакансии {vacancy_id}")

            if idx < len(vacancy_ids):
                await self.ctx.page_humanizer.wait(DelayType.BETWEEN_VACANCIES, page)

        Logger.milestone(
            f"Отклики: {self.ctx.applications_ok} ok, "
            f"{self.ctx.applications_failed} ошибок из {self.ctx.applications_total}"
        )

    async def _process_vacancy(
        self,
        page: Page,
        vacancy_id: str,
        dialogs: ApplicationDialogs,
    ) -> bool:
        vacancy = await self.ctx.db.get_vacancy(vacancy_id)
        if vacancy is None:
            msg = f"vacancy {vacancy_id}: данные не найдены в БД"
            self.ctx.run_errors.append(msg)
            Logger.warning(msg)
            return False

        if not vacancy.url:
            msg = f"vacancy {vacancy_id}: URL не найден"
            self.ctx.run_errors.append(msg)
            Logger.warning(msg)
            return False

        try:
            await self._open_vacancy(page, vacancy.url)
        except NavigationError as e:
            msg = f"vacancy {vacancy_id}: {e}"
            self.ctx.run_errors.append(msg)
            Logger.warning(msg)
            return False

        if not await self._click_apply_button(page):
            self.ctx.run_errors.append(f"vacancy {vacancy_id}: кнопка отклика не найдена")
            await self._return_to_search(page)
            return False

        screen = await dialogs.detect_screen(page)
        Logger.debug(f"vacancy {vacancy_id}: экран {screen.value}")

        success = await dialogs.handle_screen(
            page,
            screen,
            cover_letter_text=DEFAULT_COVER_LETTER,
        )

        if not success:
            self.ctx.run_errors.append(f"vacancy {vacancy_id}: экран {screen.value}")
            Logger.debug(f"vacancy {vacancy_id}: экран {screen.value}")

        await self._return_to_search(page)
        return success

    async def _open_vacancy(self, page: Page, vacancy_url: str) -> None:
        Logger.debug(f"URL: {vacancy_url}")
        await self.ctx.page_humanizer.navigate(
            page,
            url=vacancy_url,
            save_name=self._vacancy_save_name(vacancy_url),
        )

    async def _return_to_search(self, page: Page) -> None:
        await self.ctx.page_humanizer.navigate(
            page,
            back=True,
            save_name="search_return",
        )

    async def _click_apply_button(self, page: Page) -> bool:
        response_btn = page.locator(VacancyPageSelectors.RESPONSE_BUTTON).first
        if await response_btn.count() == 0:
            Logger.debug("Кнопка отклика не найдена")
            return False

        await self.ctx.page_humanizer.human_click(page, response_btn)
        return True

    @staticmethod
    def _vacancy_save_name(vacancy_url: str) -> str:
        match = re.search(r"/vacancy/(\d+)", vacancy_url)
        return f"vacancy_{match.group(1)}" if match else "vacancy"
