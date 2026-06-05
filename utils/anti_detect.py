import random
from playwright.async_api import Page


async def random_mouse_move(page: Page, count: int = 5) -> None:
    """Случайные движения мыши для анти-детекта"""
    for _ in range(count):
        x = random.randint(100, 800)
        y = random.randint(100, 600)
        await page.mouse.move(x, y)
        await page.wait_for_timeout(random.randint(200, 800))


async def random_delay(page: Page, min_ms: int = 200, max_ms: int = 800) -> None:
    """Случайная задержка в миллисекундах"""
    delay = random.randint(min_ms, max_ms)
    await page.wait_for_timeout(delay)
