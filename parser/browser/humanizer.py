"""Человекоподобное взаимодействие со страницей, навигация и сохранение HTML"""

import asyncio
import random
import re
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Final, Optional, Union

from playwright.async_api import Error as PlaywrightError, Locator, Page, TimeoutError as PlaywrightTimeoutError

from parser.browser.playwright_errors import is_browser_closed_error, raise_browser_closed
from parser.errors import BrowserClosedError, NavigationError
from parser.log_retention import prune_files
from parser.logger import LogLevel, LogWhen, log

ClickTarget = Union[str, Locator]

GOTO_TIMEOUT_MS: Final = 15_000
GOTO_WAIT_UNTIL: Final = "commit"
MAX_PAGE_HTML_FILES = 10


class ProfileType(str, Enum):
    FAST = "fast"
    NORMAL = "normal"
    SAFE = "safe"


PROFILE_MULTIPLIERS: dict[ProfileType, float] = {
    ProfileType.FAST: 0.5,
    ProfileType.NORMAL: 1.0,
    ProfileType.SAFE: 1.5,
}


class DelayType(str, Enum):
    PAGE_LOAD = "PAGE_LOAD"
    CLICK_ACTION = "CLICK_ACTION"
    FORM_FILL = "FORM_FILL"
    BETWEEN_VACANCIES = "BETWEEN_VACANCIES"
    BETWEEN_PAGES = "BETWEEN_PAGES"
    SHORT_PAUSE = "SHORT_PAUSE"
    LONG_PAUSE = "LONG_PAUSE"
    WAIT_FOR_ELEMENT = "WAIT_FOR_ELEMENT"


DELAY_RANGES: dict[DelayType, tuple[int, int]] = {
    DelayType.PAGE_LOAD: (5000, 10000),
    DelayType.CLICK_ACTION: (2000, 4000),
    DelayType.FORM_FILL: (3000, 6000),
    DelayType.BETWEEN_VACANCIES: (15000, 30000),
    DelayType.BETWEEN_PAGES: (6000, 12000),
    DelayType.SHORT_PAUSE: (1500, 3000),
    DelayType.LONG_PAUSE: (6000, 12000),
    DelayType.WAIT_FOR_ELEMENT: (5000, 10000),
}


class PageHumanizer:
    """Паузы, действия, навигация и сохранение HTML страниц."""

    def __init__(
        self,
        profile: ProfileType = ProfileType.SAFE,
        logs_dir: Optional[Path] = None,
    ) -> None:
        if profile not in PROFILE_MULTIPLIERS:
            raise ValueError(
                f"Invalid profile: {profile}. "
                f"Must be one of: {', '.join(p.value for p in ProfileType)}"
            )

        self.profile = profile
        self.pages_dir: Optional[Path] = None
        if logs_dir is not None:
            self.pages_dir = logs_dir / "pages"
            self.pages_dir.mkdir(parents=True, exist_ok=True)

    def get_delay(self, delay_type: DelayType) -> int:
        min_ms, max_ms = DELAY_RANGES[delay_type]
        multiplier = PROFILE_MULTIPLIERS[self.profile]
        min_ms = int(min_ms * multiplier)
        max_ms = int(max_ms * multiplier)
        return random.randint(min_ms, max_ms)

    async def wait(self, delay_type: DelayType, page: Optional[Page] = None) -> None:
        delay_ms = self.get_delay(delay_type)

        try:
            if page:
                await page.wait_for_timeout(delay_ms)
            else:
                await asyncio.sleep(delay_ms / 1000.0)
        except Exception as exc:
            raise_browser_closed(exc)
            raise

    async def human_click(
        self,
        page: Page,
        target: ClickTarget,
        *,
        pause_before: bool = True,
        pause_after: DelayType | None = DelayType.CLICK_ACTION,
    ) -> None:
        """Клик с анти-детект паузами до и после действия."""
        if pause_before:
            await self.wait(DelayType.SHORT_PAUSE, page)

        try:
            if isinstance(target, str):
                await page.click(target)
            else:
                await target.click()
        except Exception as exc:
            raise_browser_closed(exc)
            raise

        if pause_after is not None:
            await self.wait(pause_after, page)

    async def human_fill(
        self,
        page: Page,
        target: ClickTarget,
        value: str,
        *,
        focus_first: bool = False,
    ) -> None:
        """Заполнение поля с анти-детект паузами. focus_first=True для textarea."""
        await self.wait(DelayType.SHORT_PAUSE, page)

        try:
            if focus_first:
                locator = page.locator(target) if isinstance(target, str) else target
                await locator.click()
                await self.wait(DelayType.SHORT_PAUSE, page)
                await locator.fill(value)
            elif isinstance(target, str):
                await page.fill(target, value)
            else:
                await target.fill(value)
        except Exception as exc:
            raise_browser_closed(exc)
            raise

        await self.wait(DelayType.FORM_FILL, page)

    async def random_mouse_move(self, page: Page, count: int = 5) -> None:
        """Случайные движения мыши для анти-детекта."""
        for _ in range(count):
            x = random.randint(100, 800)
            y = random.randint(100, 600)
            await page.mouse.move(x, y)
            await page.wait_for_timeout(random.randint(200, 800))

    async def navigate(
        self,
        page: Page,
        *,
        save_name: str,
        url: Optional[str] = None,
        click: Optional[ClickTarget] = None,
        back: bool = False,
        delay: DelayType = DelayType.PAGE_LOAD,
        click_pause_before: bool = True,
        click_pause_after: DelayType | None = DelayType.SHORT_PAUSE,
        save_html: bool = True,
    ) -> None:
        """Переходит на страницу через goto, go_back или клик и опционально сохраняет HTML."""
        if sum((url is not None, click is not None, back)) != 1:
            raise ValueError("Укажите ровно один способ перехода: url, click или back=True")

        try:
            if back:
                await page.go_back(timeout=GOTO_TIMEOUT_MS, wait_until=GOTO_WAIT_UNTIL)
            elif url is not None:
                await page.goto(url, timeout=GOTO_TIMEOUT_MS, wait_until=GOTO_WAIT_UNTIL)
            elif click is not None:
                await self.human_click(
                    page,
                    click,
                    pause_before=click_pause_before,
                    pause_after=click_pause_after,
                )
        except (PlaywrightTimeoutError, OSError) as e:
            if is_browser_closed_error(e):
                raise BrowserClosedError("Браузер закрыт пользователем") from e
            raise NavigationError(str(e)) from e
        except PlaywrightError as e:
            raise_browser_closed(e)
            raise

        await self.wait(delay, page)
        if save_html:
            await self.save_page(page, save_name)

    @staticmethod
    def _sanitize_name(name: str) -> str:
        name = re.sub(r"[^\w\-]+", "_", name.strip())
        return name[:80] or "page"

    @log(LogLevel.DEBUG, lambda self, page, name, result: f"HTML сохранён: {result}", when=LogWhen.AFTER)
    async def save_page(self, page: Page, name: str) -> Optional[Path]:
        """Сохраняет HTML текущей страницы без перехода."""
        if self.pages_dir is None:
            return None

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{timestamp}_{self._sanitize_name(name)}.html"
        filepath = self.pages_dir / filename

        try:
            html = await page.content()
        except Exception as exc:
            raise_browser_closed(exc)
            raise

        filepath.write_text(html, encoding="utf-8")
        prune_files(self.pages_dir, "*.html", MAX_PAGE_HTML_FILES)
        return filepath
