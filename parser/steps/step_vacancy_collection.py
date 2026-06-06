"""Шаг: сбор вакансий со страницы поиска"""

import re
from typing import List, Optional

from playwright.async_api import Page

from parser.browser import (
    DelayType,
    SearchPageSelectors,
    is_captcha_present,
    resolve_captcha_if_present,
)
from parser.logger import Logger, LogLevel, LogWhen, log
from parser.dto import Vacancy
from parser.errors import RunError
from parser.settings import vacancy_url
from parser.steps.base import Step


class VacancyCollectionStep(Step):
    VACANCIES_PER_PAGE = 50

    @staticmethod
    def _parse_vacancies_count(title_text: str) -> Optional[int]:
        """Извлекает количество вакансий из заголовка страницы поиска."""
        match = re.search(r"Найден[ао]? ([\d\s]+) ваканси", title_text)
        if not match:
            return None

        count_str = (
            match.group(1)
            .replace(" ", "")
            .replace("\xa0", "")
            .replace("\u2009", "")
        )
        return int(count_str)

    async def run(self) -> None:
        await self._collect_with_captcha_retry()
        if self.ctx.vacancies_count == 0:
            raise RunError("Вакансии не найдены")

    async def _collect_with_captcha_retry(self) -> None:
        while True:
            captcha_detected = await self._collect(self.ctx.page)

            if not captcha_detected:
                return

            if not await resolve_captcha_if_present(self.ctx.page):
                if self.ctx.collected_count == 0:
                    raise RunError("Капча не решена")
                return

    @log(
        LogLevel.SUCCESS,
        lambda self, page, **_: (
            f"Собрано: {self.ctx.collected_count} из {self.ctx.vacancies_count}"
            if self.ctx.collected_count
            else None
        ),
        when=LogWhen.AFTER,
    )
    async def _collect(self, page: Page) -> bool:
        total_count = await self._get_vacancies_count(page)

        if total_count == 0:
            Logger.warning("Вакансии не найдены")
            return False

        pages_to_parse = min(
            self.ctx.options.max_pages,
            (total_count + self.VACANCIES_PER_PAGE - 1) // self.VACANCIES_PER_PAGE,
        )
        Logger.info(
            f"Парсинг {pages_to_parse} стр. из {total_count:,} вакансий "
            f"(MAX_PAGES={self.ctx.options.max_pages})"
        )

        await self.ctx.page_humanizer.save_page(page, "search_page_1")

        vacancies, captcha_detected = await self._parse_vacancies_pages(page, total_count)

        stats = {
            "total_found": total_count,
            "collected": len(vacancies),
            "pages_parsed": pages_to_parse,
        }
        await self.ctx.db.save_collection_stats(stats)

        self.ctx.vacancies_count = total_count
        self.ctx.collected_count = len(vacancies)
        self.ctx.vacancy_ids = [v.id for v in vacancies]

        return captcha_detected

    async def _get_vacancies_count(self, page: Page) -> int:
        title_locator = page.locator(SearchPageSelectors.TITLE_H1).first
        timeout = self.ctx.page_humanizer.get_delay(DelayType.WAIT_FOR_ELEMENT)
        await title_locator.wait_for(state="visible", timeout=timeout)
        title_text = await title_locator.text_content()
        if not title_text:
            Logger.warning("Не удалось получить заголовок страницы поиска")
            return 0

        count = self._parse_vacancies_count(title_text)
        if count is not None:
            if count > 2000:
                Logger.error(f"Найдено вакансий: {count:,}")
            else:
                Logger.success(f"Найдено вакансий: {count:,}")
            return count

        Logger.warning(f"Не удалось распарсить количество: {title_text}")
        return 0

    async def _parse_vacancies_pages(
        self, page: Page, total_count: int
    ) -> tuple[List[Vacancy], bool]:
        vacancies: List[Vacancy] = []
        pages_to_parse = min(
            self.ctx.options.max_pages,
            (total_count + self.VACANCIES_PER_PAGE - 1) // self.VACANCIES_PER_PAGE,
        )

        for page_num in range(1, pages_to_parse + 1):
            vacancies_on_page = await self._parse_vacancy_list(page)
            vacancies.extend(vacancies_on_page)

            percentage = page_num / pages_to_parse * 100 if pages_to_parse > 0 else 0
            Logger.info(
                f"Стр. {page_num}/{pages_to_parse} ({percentage:.0f}%): "
                f"+{len(vacancies_on_page)}, всего {len(vacancies)}"
            )

            if await is_captcha_present(page):
                Logger.warning("Капча обнаружена во время парсинга")
                return vacancies, True

            if page_num < pages_to_parse:
                await self._go_to_next_page(page, page_num)

        return vacancies, False

    async def _parse_vacancy_list(self, page: Page) -> List[Vacancy]:
        vacancies: List[Vacancy] = []
        vacancy_cards = await page.locator(SearchPageSelectors.VACANCY_CARD).all()

        for card in vacancy_cards:
            title_link = card.locator(SearchPageSelectors.VACANCY_TITLE)

            if await title_link.count() == 0:
                continue

            link = await title_link.get_attribute("href")
            if not link:
                continue

            match = re.search(r"/vacancy/(\d+)", link)
            if not match:
                continue

            vacancy_id = match.group(1)
            if await self.ctx.db.vacancy_exists(vacancy_id):
                continue

            title = await self._safe_get_text(card, SearchPageSelectors.VACANCY_TITLE)
            company = await self._extract_company(card)
            salary = await self._extract_salary(card)

            vacancy = Vacancy(
                id=vacancy_id,
                title=title,
                company=company,
                salary=salary,
                description="",
                url=vacancy_url(vacancy_id),
            )

            vacancies.append(vacancy)
            await self.ctx.db.save_vacancy(vacancy)

        return vacancies

    async def _extract_company(self, card) -> str:
        for selector in (
            SearchPageSelectors.VACANCY_EMPLOYER_TEXT,
            SearchPageSelectors.VACANCY_EMPLOYER,
        ):
            company = await self._safe_get_text(card, selector)
            if company:
                return company.strip()
        return ""

    async def _extract_salary(self, card) -> str:
        salary = await self._safe_get_text(card, SearchPageSelectors.VACANCY_SALARY)
        if salary:
            return salary.strip()

        full_text = await card.text_content()
        salary_match = re.search(
            r"(от [\d ]+ руб\.|до [\d ]+ руб\.|[\d ]+ – [\d ]+ руб\.)",
            full_text or "",
        )
        return salary_match.group(1) if salary_match else ""

    async def _go_to_next_page(self, page: Page, current_page: int) -> None:
        next_page = current_page + 1

        next_button = page.locator(
            f'{SearchPageSelectors.PAGE_BUTTON}[href*="{SearchPageSelectors.PAGE_BUTTON_HREF_PATTERN.format(page=next_page)}"]'
        )

        if await next_button.count() == 0:
            next_button = page.locator(
                f'{SearchPageSelectors.PAGE_BUTTON}[href*="{SearchPageSelectors.PAGE_BUTTON_HREF_PATTERN_START.format(page=next_page)}"]'
            )

        if await next_button.count() > 0:
            await self.ctx.page_humanizer.navigate(
                page,
                click=next_button.first,
                save_name=f"search_page_{next_page}",
                delay=DelayType.BETWEEN_PAGES,
                click_pause_after=DelayType.SHORT_PAUSE,
            )
        else:
            Logger.warning(f"Кнопка страницы {next_page} не найдена")

    async def _safe_get_text(self, card, selector: str) -> str:
        element = card.locator(selector)
        if await element.count() > 0:
            return (await element.text_content()) or ""
        return ""
