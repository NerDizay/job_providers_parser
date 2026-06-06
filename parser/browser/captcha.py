"""Детект капчи и ожидание ручного решения"""

from typing import Callable, Optional

from playwright.async_api import Page

from parser.browser.selectors import CaptchaPageSelectors
from parser.logger import Logger, LogLevel, LogWhen, log


WaitCallback = Callable[[], None]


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


async def wait_until_resolved(
    page: Page,
    *,
    on_wait: Optional[WaitCallback] = None,
) -> bool:
    """Ждёт, пока пользователь решит капчу. True — капчи больше нет."""
    if not await is_captcha_present(page):
        return True

    Logger.error("Капча обнаружена!")
    Logger.milestone("Реши капчу в браузере, затем Enter в терминале")

    if on_wait is not None:
        on_wait()
    else:
        input("Нажми Enter когда капча решена...")

    if await is_captcha_present(page):
        Logger.error("Капча не решена")
        return False

    Logger.success("Капча решена, продолжаем...")
    return True


async def resolve_captcha_if_present(page: Page) -> bool:
    """True — можно продолжать, False — капча не решена."""
    if not await is_captcha_present(page):
        return True
    return await wait_until_resolved(page)
