"""Утилиты для проверки капчи"""

from playwright.async_api import Page
from core.selectors import CaptchaPageSelectors
from utils.formatters import TerminalFormatter


async def is_captcha_present(page: Page) -> bool:
    """
    Проверка наличия капчи на странице
    
    Args:
        page: Текущая страница
        
    Returns:
        True если капча обнаружена
    """
    try:
        # Проверяем по картинке капчи (самый надежный индикатор)
        captcha_picture = page.locator(CaptchaPageSelectors.CAPTCHA_PICTURE)
        if await captcha_picture.count() > 0:
            TerminalFormatter.print_warning("⚠️  Обнаружена КАПЧА (по картинке)!")
            return True
        
        # Проверяем по полю ввода капчи
        captcha_input = page.locator(CaptchaPageSelectors.CAPTCHA_INPUT)
        if await captcha_input.count() > 0:
            TerminalFormatter.print_warning("⚠️  Обнаружена КАПЧА (по полю ввода)!")
            return True
        
        # Проверяем по форме капчи
        captcha_form = page.locator(CaptchaPageSelectors.CAPTCHA_FORM)
        if await captcha_form.count() > 0:
            TerminalFormatter.print_warning("⚠️  Обнаружена КАПЧА (по форме)!")
            return True
        
        return False
        
    except Exception as e:
        TerminalFormatter.print_error(f"Ошибка проверки капчи: {e}")
        return False


async def wait_for_captcha(page: Page, timeout_ms: int = 10000) -> bool:
    """
    Ожидание появления капчи
    
    Args:
        page: Текущая страница
        timeout_ms: Таймаут ожидания в миллисекундах
        
    Returns:
        True если капча появилась
    """
    try:
        await page.wait_for_selector(
            CaptchaPageSelectors.CAPTCHA_PICTURE,
            timeout=timeout_ms
        )
        TerminalFormatter.print_warning("⚠️  Капча появилась!")
        return True
    except Exception:
        return False
