"""Детект капчи и ожидание ручного решения"""

import asyncio

from playwright.async_api import Page

from parser.browser.selectors import CaptchaPageSelectors
from parser.logger import Logger, LogLevel, LogWhen, log

CAPTCHA_PAGE_READY_TIMEOUT_SECONDS = 15.0


async def is_captcha_present(page: Page) -> bool:
    """Проверка наличия капчи на странице."""
    if await _has_captcha_picture(page):
        return True
    if await _has_captcha_input(page):
        return True
    if await _has_captcha_form(page):
        return True
    return False


@log(
    LogLevel.WARNING,
    lambda page, result: "Обнаружена КАПЧА (по картинке)!" if result else None,
    when=LogWhen.AFTER,
)
async def _has_captcha_picture(page: Page) -> bool:
    captcha_picture = page.locator(CaptchaPageSelectors.CAPTCHA_PICTURE)
    return await captcha_picture.count() > 0


@log(
    LogLevel.WARNING,
    lambda page, result: "Обнаружена КАПЧА (по полю ввода)!" if result else None,
    when=LogWhen.AFTER,
)
async def _has_captcha_input(page: Page) -> bool:
    captcha_input = page.locator(CaptchaPageSelectors.CAPTCHA_INPUT)
    return await captcha_input.count() > 0


@log(
    LogLevel.WARNING,
    lambda page, result: "Обнаружена КАПЧА (по форме)!" if result else None,
    when=LogWhen.AFTER,
)
async def _has_captcha_form(page: Page) -> bool:
    captcha_form = page.locator(CaptchaPageSelectors.CAPTCHA_FORM)
    return await captcha_form.count() > 0


async def wait_for_captcha_page_ready(
    page: Page,
    *,
    timeout_seconds: float = CAPTCHA_PAGE_READY_TIMEOUT_SECONDS,
) -> None:
    """Ждёт появления элементов капчи, чтобы не принять пустую загрузку за «решено»."""
    if "captcha" not in page.url.lower():
        return

    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout_seconds
    while loop.time() < deadline:
        if await is_captcha_present(page):
            return
        await asyncio.sleep(0.2)


async def is_captcha_resolved(page: Page) -> bool:
    """True — капча решена: редирект с /captcha или элементы исчезли."""
    if "captcha" not in page.url.lower():
        return True
    return not await is_captcha_present(page)


async def wait_until_resolved(
    page: Page,
    *,
    timeout_seconds: float | None = None,
    poll_interval_seconds: float | None = None,
) -> bool:
    """Ждёт, пока пользователь решит капчу в браузере. True — капчи больше нет."""
    from parser.settings import (
        CAPTCHA_POLL_INTERVAL_SECONDS,
        CAPTCHA_WAIT_TIMEOUT_SECONDS,
    )

    timeout = (
        CAPTCHA_WAIT_TIMEOUT_SECONDS
        if timeout_seconds is None
        else timeout_seconds
    )
    poll_interval = (
        CAPTCHA_POLL_INTERVAL_SECONDS
        if poll_interval_seconds is None
        else poll_interval_seconds
    )

    await wait_for_captcha_page_ready(page)

    if await is_captcha_resolved(page):
        return True

    Logger.error("Капча обнаружена!")
    Logger.milestone("Реши капчу в браузере — продолжим автоматически")

    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout

    while loop.time() < deadline:
        await asyncio.sleep(poll_interval)
        if await is_captcha_resolved(page):
            Logger.success("Капча решена, продолжаем...")
            return True

    Logger.error("Таймаут ожидания решения капчи")
    return False


async def resolve_captcha_if_present(page: Page) -> bool:
    """True — можно продолжать, False — капча не решена."""
    await wait_for_captcha_page_ready(page)
    if await is_captcha_resolved(page):
        return True
    return await wait_until_resolved(page)
