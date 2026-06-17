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
from parser.browser.vacancy_page import extract_full_description, needs_full_description
from parser.errors import NavigationError
from parser.logger import Logger, LogLevel, LogWhen, log
from parser.dto import Vacancy
from parser.errors import RunError
from parser.search import search_page_url
from parser.settings import vacancy_url
from parser.steps.base import Step
from parser.collection_mode import CollectionMode
from parser.steps.context import DescriptionCollectionStrategy


class VacancyCollectionStep(Step):
    VACANCIES_PER_PAGE = 50

    @staticmethod
    def _parse_vacancies_count(title_text: str) -> Optional[int]:
        """Извлекает количество вакансий из заголовка страницы поиска."""
        match = re.search(
            r"Найден[ао]? ([\d\s]+) (?:подходящ\w+ )?ваканси",
            title_text,
        )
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
            f"Собрано: {self.ctx.collected_count} из {self.ctx.vacancies_count} "
            f"({self.ctx.new_count} новых)"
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
        mode_label = (
            "подборка под резюме"
            if self.ctx.options.collection_mode == CollectionMode.RECOMMENDATIONS
            else "поиск"
        )
        Logger.info(
            f"Парсинг {pages_to_parse} стр. из {total_count:,} вакансий "
            f"({mode_label}, MAX_PAGES={self.ctx.options.max_pages}, "
            f"описание={self.ctx.options.description_collection.value})"
        )

        await self.ctx.page_humanizer.save_page(page, "search_page_1")

        search_config_id = await self.ctx.db.get_search_config_id_for_collection(
            self.ctx.options.collection_mode.value
        )

        vacancies, processed_count, captcha_detected = await self._parse_vacancies_pages(
            page, total_count, search_config_id
        )

        stats = {
            "total_found": total_count,
            "collected": processed_count,
            "pages_parsed": pages_to_parse,
        }
        await self.ctx.db.save_collection_stats(stats)

        self.ctx.vacancies_count = total_count
        self.ctx.collected_count = processed_count
        self.ctx.new_count = len(vacancies)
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
        self, page: Page, total_count: int, search_config_id: int
    ) -> tuple[List[Vacancy], int, bool]:
        vacancies: List[Vacancy] = []
        processed_ids: set[str] = set()
        pages_to_parse = min(
            self.ctx.options.max_pages,
            (total_count + self.VACANCIES_PER_PAGE - 1) // self.VACANCIES_PER_PAGE,
        )

        for page_num in range(1, pages_to_parse + 1):
            vacancies_on_page, cards_on_page, page_ids, captcha_on_page = (
                await self._parse_vacancy_list(page, search_config_id)
            )
            vacancies.extend(vacancies_on_page)
            processed_ids.update(page_ids)

            percentage = page_num / pages_to_parse * 100 if pages_to_parse > 0 else 0
            Logger.info(
                f"Стр. {page_num}/{pages_to_parse} ({percentage:.0f}%): "
                f"{cards_on_page} на стр., +{len(vacancies_on_page)} новых, "
                f"всего {len(processed_ids)} обработано"
            )

            if captcha_on_page or await is_captcha_present(page):
                Logger.warning("Капча обнаружена во время парсинга")
                return vacancies, len(processed_ids), True

            if page_num < pages_to_parse:
                await self._go_to_next_page(page, page_num)

        return vacancies, len(processed_ids), False

    async def _parse_vacancy_list(
        self, page: Page, search_config_id: int
    ) -> tuple[List[Vacancy], int, set[str], bool]:
        vacancies: List[Vacancy] = []
        processed_ids: set[str] = set()
        pending: List[tuple[Vacancy, bool]] = []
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
            already_exists = await self.ctx.db.vacancy_exists(vacancy_id)

            title = await self._safe_get_text(card, SearchPageSelectors.VACANCY_TITLE)
            company = await self._extract_company(card)
            salary = await self._extract_salary(card)
            snippet = await self._extract_snippet(card)

            pending.append(
                (
                    Vacancy(
                        id=vacancy_id,
                        title=title,
                        company=company,
                        salary=salary,
                        description=snippet,
                        url=vacancy_url(vacancy_id),
                    ),
                    already_exists,
                )
            )

        search_url = page.url
        captcha_detected = False

        for vacancy, already_exists in pending:
            vacancy.description = await self._resolve_description(
                page, vacancy, already_exists, search_url
            )
            await self.ctx.db.save_vacancy(vacancy)
            await self.ctx.db.link_vacancy_search_config(vacancy.id, search_config_id)
            processed_ids.add(vacancy.id)
            if not already_exists:
                vacancies.append(vacancy)

            if await is_captcha_present(page):
                captcha_detected = True
                break

        return vacancies, len(pending), processed_ids, captcha_detected

    async def _resolve_description(
        self,
        page: Page,
        vacancy: Vacancy,
        already_exists: bool,
        search_url: str,
    ) -> str:
        snippet = vacancy.description

        if self.ctx.options.description_collection == DescriptionCollectionStrategy.SNIPPET:
            return snippet

        if already_exists:
            existing = await self.ctx.db.get_vacancy(vacancy.id)
            if existing and not needs_full_description(existing.description):
                return existing.description

        if not needs_full_description(snippet):
            return snippet

        full_description = await self._fetch_full_description(
            page, vacancy.id, search_url
        )
        return full_description or snippet

    async def _fetch_full_description(
        self, page: Page, vacancy_id: str, return_url: str
    ) -> str:
        try:
            await self.ctx.page_humanizer.navigate(
                page,
                url=vacancy_url(vacancy_id),
                save_name=f"vacancy_{vacancy_id}",
                delay=DelayType.PAGE_LOAD,
            )
        except NavigationError:
            Logger.warning(f"Не удалось открыть вакансию {vacancy_id}")
            return ""

        if await is_captcha_present(page):
            return ""

        description = await extract_full_description(page, self.ctx.page_humanizer)

        try:
            await self.ctx.page_humanizer.navigate(
                page,
                url=return_url,
                save_name="search_return",
                delay=DelayType.SHORT_PAUSE,
            )
        except NavigationError:
            Logger.warning("Не удалось вернуться на страницу поиска")

        return description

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
        for selector in (
            SearchPageSelectors.VACANCY_SALARY,
            SearchPageSelectors.VACANCY_SALARY_LEGACY,
        ):
            salary = self._normalize_text(await self._safe_get_text(card, selector))
            if self._looks_like_salary(salary):
                return salary

        labels = card.locator('[class*="compensation-labels"] span')
        for index in range(await labels.count()):
            salary = self._normalize_text(
                (await labels.nth(index).text_content()) or ""
            )
            if self._looks_like_salary(salary):
                return salary

        full_text = self._normalize_text(await card.text_content() or "")
        salary_match = re.search(
            r"(?:от |до )?[\d\s\u00a0\u2009]+(?:[–-][\d\s\u00a0\u2009]+)?\s*(?:₽|руб\.)",
            full_text,
        )
        return salary_match.group(0) if salary_match else ""

    async def _extract_snippet(self, card) -> str:
        parts: List[str] = []
        for selector in (
            SearchPageSelectors.VACANCY_SNIPPET_RESPONSIBILITY,
            SearchPageSelectors.VACANCY_SNIPPET_REQUIREMENT,
        ):
            text = self._normalize_text(await self._safe_get_text(card, selector))
            if text:
                parts.append(text)
        return "\n\n".join(parts)

    @staticmethod
    def _looks_like_salary(text: str) -> bool:
        if not text:
            return False
        lowered = text.lower()
        return "₽" in text or "руб" in lowered

    @staticmethod
    def _normalize_text(text: str) -> str:
        return " ".join(text.split()).strip()

    async def _go_to_next_page(self, page: Page, current_page: int) -> None:
        if self.ctx.options.collection_mode == CollectionMode.RECOMMENDATIONS:
            await self._go_to_next_page_via_pager(page, current_page)
            return

        # hh.ru: page=0 — первая страница; после current_page (1-based) идём на page=current_page
        url_page = current_page
        next_url = search_page_url(page.url, url_page)

        await self.ctx.page_humanizer.navigate(
            page,
            url=next_url,
            save_name=f"search_page_{current_page + 1}",
            delay=DelayType.BETWEEN_PAGES,
        )

    async def _go_to_next_page_via_pager(self, page: Page, current_page: int) -> None:
        """Переход по кнопкам пагинации (сохраняет search_session_id в URL)."""
        next_page_num = current_page + 1
        save_name = f"search_page_{next_page_num}"

        next_btn = page.locator(SearchPageSelectors.PAGER_NEXT).first
        if await next_btn.count() > 0:
            await self.ctx.page_humanizer.navigate(
                page,
                click=next_btn,
                save_name=save_name,
                delay=DelayType.BETWEEN_PAGES,
            )
            self.ctx.search_url = page.url
            return

        page_links = page.locator(SearchPageSelectors.PAGE_BUTTON)
        for index in range(await page_links.count()):
            link = page_links.nth(index)
            label = (await link.text_content() or "").strip()
            if label == str(next_page_num):
                await self.ctx.page_humanizer.navigate(
                    page,
                    click=link,
                    save_name=save_name,
                    delay=DelayType.BETWEEN_PAGES,
                )
                self.ctx.search_url = page.url
                return

        raise NavigationError(f"Кнопка страницы {next_page_num} не найдена")

    async def _safe_get_text(self, card, selector: str) -> str:
        element = card.locator(selector)
        if await element.count() > 0:
            return (await element.text_content()) or ""
        return ""
