"""Управление браузером Playwright"""

from datetime import datetime
from pathlib import Path
from typing import Any, cast

from playwright.async_api import (
    Browser as BrowserPlaywright,
    Page,
    Playwright,
    async_playwright,
)

from parser.log_retention import reserve_slot
from parser.logger import Logger, LogLevel, LogWhen, log


class Browser:
    """Браузер Playwright с HAR и cookies."""

    MAX_HAR_FILES = 1

    def __init__(
        self,
        playwright: Playwright,
        browser: BrowserPlaywright,
        page: Page,
    ) -> None:
        self.playwright = playwright
        self.browser = browser
        self.page = page

    @staticmethod
    def get_har_path(logs_dir: Path) -> Path:
        har_dir = logs_dir / "har"
        har_dir.mkdir(parents=True, exist_ok=True)
        reserve_slot(har_dir, "*.har", Browser.MAX_HAR_FILES)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return har_dir / f"session_{timestamp}.har"

    @classmethod
    @log(
        LogLevel.ERROR,
        lambda cls, headless, logs_dir, error: f"Ошибка запуска браузера: {error}",
        when=LogWhen.ERROR,
    )
    async def start(cls, *, headless: bool, logs_dir: Path) -> "Browser":
        from parser.settings import RECORD_HAR

        try:
            playwright = await async_playwright().start()
            browser = await playwright.chromium.launch(headless=headless)
        except (OSError, RuntimeError) as e:
            raise BrowserError(f"Не удалось запустить браузер: {e}")

        if RECORD_HAR:
            har_path = cls.get_har_path(logs_dir)
            page = await browser.new_page(
                record_har_path=str(har_path),
                record_har_mode="minimal",
            )
            Logger.debug(f"Запись HAR: {har_path}")
        else:
            page = await browser.new_page()

        return cls(playwright, browser, page)

    async def add_cookies(self, cookies: list[dict[str, Any]]) -> None:
        await self.page.context.add_cookies(cast(Any, cookies))

    async def get_cookies(self) -> list[dict[str, Any]]:
        return cast(list[dict[str, Any]], await self.page.context.cookies())

    async def close(self) -> None:
        try:
            await self.page.context.close()
        except Exception as exc:
            Logger.warning(f"Не удалось закрыть контекст браузера: {exc}")

        try:
            await self.browser.close()
        except Exception as exc:
            Logger.warning(f"Не удалось закрыть браузер: {exc}")

        try:
            await self.playwright.stop()
        except Exception as exc:
            Logger.warning(f"Не удалось остановить Playwright: {exc}")
