"""Парсинг страницы вакансии"""

from playwright.async_api import Page, TimeoutError as PlaywrightTimeoutError

from parser.browser.humanizer import DelayType, PageHumanizer
from parser.browser.selectors import VacancyPageSelectors


def needs_full_description(text: str) -> bool:
    """Снипет из выдачи короткий и часто обрезан — нужна страница вакансии."""
    if not text:
        return True
    if text.rstrip().endswith("..."):
        return True
    return len(text) < 400


def normalize_description(text: str) -> str:
    parts = [line.strip() for line in text.splitlines() if line.strip()]
    return "\n\n".join(parts)


async def extract_full_description(page: Page, humanizer: PageHumanizer) -> str:
    locator = page.locator(VacancyPageSelectors.DESCRIPTION).first
    if await locator.count() == 0:
        return ""

    timeout = humanizer.get_delay(DelayType.WAIT_FOR_ELEMENT)
    try:
        await locator.wait_for(state="visible", timeout=timeout)
    except PlaywrightTimeoutError:
        return ""

    text = await locator.inner_text()
    return normalize_description(text or "")
