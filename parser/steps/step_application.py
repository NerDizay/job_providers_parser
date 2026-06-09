"""Шаг: автоматические отклики на вакансии"""

import re
from typing import List

from playwright.async_api import Page

from parser.browser import (
    ApplicationDialogs,
    ApplicationScreen,
    DelayType,
    VacancyPageSelectors,
    resolve_captcha_if_present,
)
from parser.browser.playwright_errors import is_browser_closed_error
from parser.errors import BrowserClosedError, NavigationError, RunError
from parser.logger import Logger
from parser.steps.base import Step
from parser.steps.context import ApplicationErrorStrategy, ApplicationMode
from parser.services.application_result import ApplicationResult
from parser.vacancy_action import RequiredAction


class ApplicationForPositionStep(Step):
    async def run(self) -> None:
        if not self.ctx.vacancy_ids:
            Logger.info("Нет вакансий для отклика")
            return

        if self.ctx.options.application_mode == ApplicationMode.HTTP:
            await self._apply_http(self.ctx.vacancy_ids)
        else:
            if not await resolve_captcha_if_present(self.ctx.page):
                raise RunError("Капча не решена")
            await self.apply_list(self.ctx.vacancy_ids)

        if self.ctx.options.application_error_strategy != ApplicationErrorStrategy.CONTINUE:
            return

        if self.ctx.applications_ok == 0 and self.ctx.applications_failed > 0:
            raise RunError(
                f"Все отклики завершились ошибкой ({self.ctx.applications_failed})"
            )

    async def _apply_http(self, vacancy_ids: List[str]) -> None:
        from parser.services.http_application import apply_to_vacancies_http
        from parser.settings import APPLICATION_HTTP_DELAY

        cover_letter = await self.ctx.db.get_cover_letter_for_vacancies(vacancy_ids)
        fail_fast = (
            self.ctx.options.application_error_strategy
            == ApplicationErrorStrategy.FAIL_FAST
        )
        result = await apply_to_vacancies_http(
            vacancy_ids,
            db=self.ctx.db,
            cover_letter=cover_letter,
            delay_seconds=APPLICATION_HTTP_DELAY,
            fail_fast=fail_fast,
        )
        self._sync_application_result(vacancy_ids, result)

    def _sync_application_result(self, vacancy_ids: List[str], result: ApplicationResult) -> None:
        self.ctx.applications_total = len(vacancy_ids)
        self.ctx.applications_ok = result.ok
        self.ctx.applications_failed = result.failed
        self.ctx.applications_skipped = result.skipped
        self.ctx.run_errors.extend(result.errors)

    async def apply_list(self, vacancy_ids: List[str]) -> None:
        if not await resolve_captcha_if_present(self.ctx.page):
            raise RunError("Капча не решена")

        dialogs = ApplicationDialogs(self.ctx.page_humanizer)
        cover_letter = await self.ctx.db.get_cover_letter_for_vacancies(vacancy_ids)
        await self._respond(
            self.ctx.page,
            vacancy_ids,
            dialogs,
            cover_letter_text=cover_letter,
        )

    async def _respond(
        self,
        page: Page,
        vacancy_ids: List[str],
        dialogs: ApplicationDialogs,
        cover_letter_text: str,
    ) -> None:
        self.ctx.applications_total = len(vacancy_ids)
        self.ctx.applications_ok = 0
        self.ctx.applications_failed = 0
        self.ctx.applications_skipped = 0
        strategy = self.ctx.options.application_error_strategy

        delay_ms = self.ctx.page_humanizer.get_delay(DelayType.BETWEEN_VACANCIES)
        Logger.milestone(f"Отклики: {len(vacancy_ids)} вакансий, стратегия {strategy.value}")
        Logger.debug(
            f"Задержка между вакансиями: ~{delay_ms / 1000:.1f} сек "
            f"(профиль: {self.ctx.page_humanizer.profile})"
        )

        for idx, vacancy_id in enumerate(vacancy_ids, 1):
            try:
                success, screen = await self._process_vacancy(
                    page, vacancy_id, dialogs, cover_letter_text
                )
            except BrowserClosedError:
                self.ctx.run_errors.append("Браузер закрыт пользователем")
                Logger.warning("Браузер закрыт — остановка откликов")
                break

            if success:
                self.ctx.applications_ok += 1
                Logger.debug(f"[{idx}/{len(vacancy_ids)}] {vacancy_id} ok")
                await self.ctx.db.mark_vacancy_responded(vacancy_id)
            elif screen is not None and screen.is_skippable:
                self.ctx.applications_skipped += 1
                if screen == ApplicationScreen.QUESTIONS_PAGE:
                    await self.ctx.db.mark_vacancy_required_action(
                        vacancy_id, RequiredAction.QUESTIONS_PAGE
                    )
                msg = f"vacancy {vacancy_id}: пропуск ({screen.value})"
                self.ctx.run_errors.append(msg)
                Logger.warning(f"[{idx}/{len(vacancy_ids)}] {msg}")
            else:
                self.ctx.applications_failed += 1
                last_error = self.ctx.run_errors[-1] if self.ctx.run_errors else vacancy_id
                Logger.warning(f"[{idx}/{len(vacancy_ids)}] {last_error}")
                if strategy == ApplicationErrorStrategy.FAIL_FAST:
                    raise RunError(f"Отклик не выполнен для вакансии {vacancy_id}")

            if idx < len(vacancy_ids):
                try:
                    await self.ctx.page_humanizer.wait(DelayType.BETWEEN_VACANCIES, page)
                except BrowserClosedError:
                    self.ctx.run_errors.append("Браузер закрыт пользователем")
                    Logger.warning("Браузер закрыт — остановка откликов")
                    break

        Logger.milestone(
            f"Отклики: {self.ctx.applications_ok} ok, "
            f"{self.ctx.applications_failed} ошибок, "
            f"{self.ctx.applications_skipped} пропущено из {self.ctx.applications_total}"
        )

        if any("Браузер закрыт" in err for err in self.ctx.run_errors):
            raise BrowserClosedError(
                f"Браузер закрыт. Успешно: {self.ctx.applications_ok}, "
                f"ошибок: {self.ctx.applications_failed}, "
                f"пропущено: {self.ctx.applications_skipped}"
            )

    async def _process_vacancy(
        self,
        page: Page,
        vacancy_id: str,
        dialogs: ApplicationDialogs,
        cover_letter_text: str,
    ) -> tuple[bool, ApplicationScreen | None]:
        try:
            return await self._process_vacancy_inner(
                page, vacancy_id, dialogs, cover_letter_text
            )
        except BrowserClosedError:
            raise
        except Exception as exc:
            if is_browser_closed_error(exc):
                raise BrowserClosedError("Браузер закрыт пользователем") from exc
            raise

    async def _process_vacancy_inner(
        self,
        page: Page,
        vacancy_id: str,
        dialogs: ApplicationDialogs,
        cover_letter_text: str,
    ) -> tuple[bool, ApplicationScreen | None]:
        vacancy = await self.ctx.db.get_vacancy(vacancy_id)
        if vacancy is None:
            msg = f"vacancy {vacancy_id}: данные не найдены в БД"
            self.ctx.run_errors.append(msg)
            Logger.warning(msg)
            return False, None

        if not vacancy.url:
            msg = f"vacancy {vacancy_id}: URL не найден"
            self.ctx.run_errors.append(msg)
            Logger.warning(msg)
            return False, None

        try:
            await self._open_vacancy(page, vacancy.url)
        except BrowserClosedError:
            raise
        except NavigationError as e:
            msg = f"vacancy {vacancy_id}: {e}"
            self.ctx.run_errors.append(msg)
            Logger.warning(msg)
            return False, None

        if not await self._click_apply_button(page):
            self.ctx.run_errors.append(f"vacancy {vacancy_id}: кнопка отклика не найдена")
            await self._return_to_search(page)
            return False, None

        screen = await dialogs.detect_screen(page)
        Logger.debug(f"vacancy {vacancy_id}: экран {screen.value}")

        success = await dialogs.handle_screen(
            page,
            screen,
            cover_letter_text=cover_letter_text,
        )

        if not success:
            self.ctx.run_errors.append(f"vacancy {vacancy_id}: экран {screen.value}")
            Logger.debug(f"vacancy {vacancy_id}: экран {screen.value}")

        await self._return_to_search(page)
        return success, screen

    async def _open_vacancy(self, page: Page, vacancy_url: str) -> None:
        Logger.debug(f"URL: {vacancy_url}")
        await self.ctx.page_humanizer.navigate(
            page,
            url=vacancy_url,
            save_name=self._vacancy_save_name(vacancy_url),
            save_html=False,
        )

    async def _return_to_search(self, page: Page) -> None:
        if self.ctx.search_url:
            await self.ctx.page_humanizer.navigate(
                page,
                url=self.ctx.search_url,
                save_name="search_return",
                delay=DelayType.SHORT_PAUSE,
                save_html=False,
            )
            return

        await self.ctx.page_humanizer.navigate(
            page,
            back=True,
            save_name="search_return",
            save_html=False,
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
