"""Тесты решения капчи через браузер."""

import asyncio
from unittest.mock import AsyncMock, patch

from parser.services.captcha_browser import resolve_captcha_via_browser


def test_resolve_captcha_via_browser_saves_cookies() -> None:
    async def run() -> None:
        db = AsyncMock()
        browser = AsyncMock()
        browser.page.goto = AsyncMock()
        goto_calls: list[str] = []

        async def track_goto(url: str, **kwargs: object) -> None:
            goto_calls.append(url)

        browser.page.goto.side_effect = track_goto
        browser.add_cookies = AsyncMock()
        browser.get_cookies = AsyncMock(return_value=[{"name": "sess", "value": "1"}])
        browser.close = AsyncMock()

        with (
            patch(
                "parser.services.captcha_browser.Browser.start",
                AsyncMock(return_value=browser),
            ),
            patch(
                "parser.services.captcha_browser.load_cookies_from_db",
                AsyncMock(return_value=[{"name": "old", "value": "0"}]),
            ),
            patch(
                "parser.services.captcha_browser.resolve_hh_base_url",
                return_value="https://tomsk.hh.ru",
            ),
            patch(
                "parser.services.captcha_browser.resolve_captcha_if_present",
                AsyncMock(return_value=True),
            ),
        ):
            ok = await resolve_captcha_via_browser(
                "https://hh.ru/account/captcha?backurl=/vacancy/1",
                db=db,
            )

        assert ok is True
        browser.add_cookies.assert_awaited_once()
        assert goto_calls == [
            "https://tomsk.hh.ru",
            "https://hh.ru/account/captcha?backurl=/vacancy/1",
        ]
        db.set_cookies.assert_awaited_once()
        browser.close.assert_awaited_once()

    asyncio.run(run())
