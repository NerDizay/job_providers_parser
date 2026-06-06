"""Экраны hh.ru после клика «Откликнуться»"""

import re
from enum import Enum
from typing import Optional

from playwright.async_api import Page

from parser.browser.humanizer import DelayType, PageHumanizer
from parser.browser.selectors import DialogSelectors, VacancyPageSelectors
from parser.logger import Logger, LogLevel, LogWhen, log


class ApplicationScreen(Enum):
    """Экран hh.ru после клика «Откликнуться»."""

    COUNTRY_CONFIRMATION = "country_confirmation"
    COVER_LETTER_DIALOG = "cover_letter_dialog"
    COVER_LETTER_PAGE = "cover_letter_page"
    QUESTIONS_PAGE = "questions_page"
    SIMPLE_RESPONSE = "simple_response"

    @property
    def is_skippable(self) -> bool:
        """Экраны без автоматизации — пропускаем вакансию и идём дальше."""
        return self in {
            ApplicationScreen.QUESTIONS_PAGE,
        }


class ApplicationDialogs:
    """Определяет и обрабатывает экран после клика «Откликнуться»."""

    def __init__(self, page_humanizer: PageHumanizer) -> None:
        self.page_humanizer = page_humanizer

    async def detect_screen(self, page: Page) -> ApplicationScreen:
        await self.page_humanizer.wait(DelayType.SHORT_PAUSE, page)

        if await self._has_country_dialog(page):
            return ApplicationScreen.COUNTRY_CONFIRMATION

        if await self._has_cover_letter_dialog(page):
            return ApplicationScreen.COVER_LETTER_DIALOG

        if await self._has_questions_page(page):
            return ApplicationScreen.QUESTIONS_PAGE

        if await self._has_cover_letter_page(page):
            return ApplicationScreen.COVER_LETTER_PAGE

        return ApplicationScreen.SIMPLE_RESPONSE

    async def handle_screen(
        self,
        page: Page,
        screen: ApplicationScreen,
        cover_letter_text: Optional[str] = None,
    ) -> bool:
        if screen == ApplicationScreen.COUNTRY_CONFIRMATION:
            return await self._handle_country_dialog(page, cover_letter_text)

        if screen in (
            ApplicationScreen.COVER_LETTER_DIALOG,
            ApplicationScreen.COVER_LETTER_PAGE,
        ):
            label = (
                "модальное окно с сопроводительным"
                if screen == ApplicationScreen.COVER_LETTER_DIALOG
                else "страница с сопроводительным"
            )
            return await self._submit_cover_letter(page, cover_letter_text, label)

        if screen == ApplicationScreen.QUESTIONS_PAGE:
            return await self._handle_questions_page(page)

        if screen == ApplicationScreen.SIMPLE_RESPONSE:
            return await self._verify_simple_response(page)

        return False

    async def _verify_simple_response(self, page: Page) -> bool:
        for selector in VacancyPageSelectors.RESPONSE_SUCCESS_INDICATORS:
            if await page.locator(selector).count() > 0:
                Logger.debug("Простой отклик выполнен")
                return True

        apply_btn = page.locator(VacancyPageSelectors.RESPONSE_BUTTON).first
        if await apply_btn.count() == 0:
            Logger.debug("Простой отклик выполнен (кнопка скрыта)")
            return True

        Logger.warning(
            "Простой отклик не подтверждён: нет признаков успеха, кнопка «Откликнуться» на месте"
        )
        return False

    async def _has_country_dialog(self, page: Page) -> bool:
        relocation_dialog = page.locator(DialogSelectors.COUNTRY_DIALOG_RELOCATION).first
        if await relocation_dialog.count() > 0:
            return True

        dialog = page.locator(DialogSelectors.COUNTRY_DIALOG).first
        if await dialog.count() > 0:
            return True

        text_dialog = page.locator(DialogSelectors.COUNTRY_DIALOG_TEXT).first
        if await text_dialog.count() > 0:
            return True

        alt_text = page.locator(DialogSelectors.COUNTRY_DIALOG_ALT_TEXT).first
        if await alt_text.count() > 0:
            return True

        return False

    async def _has_cover_letter_dialog(self, page: Page) -> bool:
        cover_input = page.locator(VacancyPageSelectors.COVER_LETTER_INPUT).first
        submit_btn = page.locator(VacancyPageSelectors.SUBMIT_BUTTON).first

        has_form = await cover_input.count() > 0
        has_popup_submit = await submit_btn.count() > 0

        return has_form and has_popup_submit

    async def _has_questions_page(self, page: Page) -> bool:
        for indicator in VacancyPageSelectors.ADDITIONAL_QUESTIONS_TEXT:
            elements = page.locator(indicator)
            if await elements.count() > 0:
                return True

        question_labels = page.locator(VacancyPageSelectors.QUESTION_LABELS)
        if await question_labels.count() > 0:
            return True

        all_inputs = page.locator(VacancyPageSelectors.QUESTION_INPUTS)
        if await all_inputs.count() > 1:
            return True

        return False

    async def _has_cover_letter_page(self, page: Page) -> bool:
        cover_input = page.locator(VacancyPageSelectors.COVER_LETTER_INPUT).first
        return await cover_input.count() > 0

    @log(LogLevel.WARNING, "Вакансия требует ответа на вопросы - пропускаем")
    async def _handle_questions_page(self, page: Page) -> bool:
        if self.page_humanizer.pages_dir is not None:
            match = re.search(r"/vacancy/(\d+)", page.url)
            name = f"questions_{match.group(1)}" if match else "questions_page"
            await self.page_humanizer.save_page(page, name)

        return False

    async def _handle_country_dialog(
        self,
        page: Page,
        cover_letter_text: Optional[str],
    ) -> bool:
        Logger.warning("Окно подтверждения страны")

        for selector in DialogSelectors.COUNTRY_CONFIRM_BUTTONS:
            confirm_btn = page.locator(selector).first
            if await confirm_btn.count() > 0:
                Logger.debug(f"Кнопка подтверждения страны: {selector}")
                await self.page_humanizer.human_click(page, confirm_btn)

                next_screen = await self.detect_screen(page)
                Logger.debug(f"Экран после страны: {next_screen.value}")
                return await self.handle_screen(page, next_screen, cover_letter_text)

        Logger.warning("Кнопка подтверждения страны не найдена")
        for selector in DialogSelectors.COUNTRY_CONFIRM_BUTTONS:
            btn = page.locator(selector).first
            count = await btn.count()
            Logger.debug(f"  {selector}: {count}")
        return False

    async def _submit_cover_letter(
        self,
        page: Page,
        cover_letter_text: Optional[str],
        label: str,
    ) -> bool:
        cover_input = page.locator(VacancyPageSelectors.COVER_LETTER_INPUT).first
        submit_btn = page.locator(VacancyPageSelectors.SUBMIT_BUTTON).first

        Logger.debug(f"Сопроводительное: {label}")

        if cover_letter_text and await cover_input.count() > 0:
            Logger.debug(f"Текст: '{cover_letter_text[:50]}...'")
            await self.page_humanizer.human_fill(
                page, cover_input, cover_letter_text, focus_first=True
            )

        if await submit_btn.count() > 0:
            await self.page_humanizer.human_click(page, submit_btn)
            return True

        return False
