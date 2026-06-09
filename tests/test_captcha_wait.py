"""Тесты автоматического ожидания решения капчи."""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from parser.browser.captcha import (
    is_captcha_resolved,
    wait_for_captcha_page_ready,
    wait_until_resolved,
)


def test_is_captcha_resolved_after_redirect() -> None:
    async def run() -> None:
        page = MagicMock()
        page.url = "https://hh.ru/vacancy/123"

        with patch(
            "parser.browser.captcha.is_captcha_present",
            AsyncMock(return_value=True),
        ):
            assert await is_captcha_resolved(page) is True

    asyncio.run(run())


def test_is_captcha_resolved_when_elements_gone() -> None:
    async def run() -> None:
        page = MagicMock()
        page.url = "https://hh.ru/account/captcha?backurl=/vacancy/1"

        with patch(
            "parser.browser.captcha.is_captcha_present",
            AsyncMock(return_value=False),
        ):
            assert await is_captcha_resolved(page) is True

    asyncio.run(run())


def test_wait_until_resolved_polls_without_enter() -> None:
    async def run() -> None:
        page = MagicMock()
        page.url = "https://hh.ru/account/captcha?backurl=/vacancy/1"

        with patch(
            "parser.browser.captcha.is_captcha_present",
            AsyncMock(side_effect=[True, True, False]),
        ):
            ok = await wait_until_resolved(
                page,
                timeout_seconds=5,
                poll_interval_seconds=0.01,
            )

        assert ok is True

    asyncio.run(run())


def test_wait_for_captcha_page_ready_waits_for_elements() -> None:
    async def run() -> None:
        page = MagicMock()
        page.url = "https://hh.ru/account/captcha?backurl=/vacancy/1"

        with patch(
            "parser.browser.captcha.is_captcha_present",
            AsyncMock(side_effect=[False, False, True]),
        ) as present_mock:
            await wait_for_captcha_page_ready(page, timeout_seconds=1)

        assert present_mock.await_count >= 3

    asyncio.run(run())


def test_wait_until_resolved_times_out() -> None:
    async def run() -> None:
        page = MagicMock()
        page.url = "https://hh.ru/account/captcha?backurl=/vacancy/1"

        with patch(
            "parser.browser.captcha.is_captcha_present",
            AsyncMock(return_value=True),
        ):
            ok = await wait_until_resolved(
                page,
                timeout_seconds=0.05,
                poll_interval_seconds=0.02,
            )

        assert ok is False

    asyncio.run(run())
