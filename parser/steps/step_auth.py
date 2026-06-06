"""Шаг: авторизация на hh.ru"""

import json
from enum import Enum
from typing import Final

from parser.errors import RunError
from parser.logger import LogLevel, LogWhen, log
from parser.browser import DelayType, LoginPageSelectors
from parser.settings import HH_EMAIL, HH_PASSWORD, LOGIN_URL
from parser.steps.base import Step

PRE_LOGIN_MOUSE_MOVES: Final = 5


class AuthPageSnapshot(str, Enum):
    LOGIN = "auth_login"
    SUCCESS = "auth_success"


class EnvVar(str, Enum):
    HH_EMAIL = "HH_EMAIL"
    HH_PASSWORD = "HH_PASSWORD"


class AuthStep(Step):
    async def run(self) -> None:
        await self._execute(use_cookies=self.ctx.options.use_cookies)

    async def _execute(self, use_cookies: bool = False) -> None:
        if use_cookies and await self._has_cookies():
            await self._load_cookies()
            return
        await self._authenticate()

    async def _has_cookies(self) -> bool:
        cookies_data = await self.ctx.db.get_cookies()
        return bool(cookies_data)

    @log(LogLevel.INFO, "Загружены cookies, авторизация пропущена", when=LogWhen.AFTER)
    async def _load_cookies(self) -> None:
        cookies_data = await self.ctx.db.get_cookies()
        if not cookies_data:
            raise RunError("Cookies не найдены в PostgreSQL")

        cookies = json.loads(cookies_data)
        await self.ctx.browser.add_cookies(cookies)

    @log(LogLevel.SUCCESS, "Cookies сохранены в PostgreSQL", when=LogWhen.AFTER)
    async def _authenticate(self) -> None:
        email = HH_EMAIL
        password = HH_PASSWORD
        if not email or not password:
            missing = []
            if not email:
                missing.append(EnvVar.HH_EMAIL)
            if not password:
                missing.append(EnvVar.HH_PASSWORD)
            raise RunError(f"Не установлены в .env: {', '.join(missing)}")

        page = self.ctx.browser.page

        await self.ctx.page_humanizer.navigate(
            page,
            url=LOGIN_URL,
            save_name=AuthPageSnapshot.LOGIN,
        )

        await self.ctx.page_humanizer.random_mouse_move(page, count=PRE_LOGIN_MOUSE_MOVES)

        await self.ctx.page_humanizer.human_click(
            page, LoginPageSelectors.LOGIN_BUTTON, pause_before=False
        )
        await self.ctx.page_humanizer.human_click(
            page, LoginPageSelectors.EMAIL_BUTTON, pause_after=DelayType.SHORT_PAUSE
        )
        await self.ctx.page_humanizer.human_fill(
            page, LoginPageSelectors.EMAIL_INPUT, email
        )
        await self.ctx.page_humanizer.human_click(
            page,
            LoginPageSelectors.PASSWORD_LOGIN_BUTTON,
            pause_after=DelayType.SHORT_PAUSE,
        )
        await self.ctx.page_humanizer.human_fill(
            page, LoginPageSelectors.PASSWORD_INPUT, password
        )
        await self.ctx.page_humanizer.human_click(
            page, LoginPageSelectors.SUBMIT_LOGIN, pause_after=DelayType.LONG_PAUSE
        )

        cookies = await self.ctx.browser.get_cookies()
        await self.ctx.db.set_cookies(json.dumps(cookies, ensure_ascii=False))

        await self.ctx.page_humanizer.save_page(page, AuthPageSnapshot.SUCCESS)

        self.ctx.page = page
