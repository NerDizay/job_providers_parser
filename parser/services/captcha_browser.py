"""Решение капчи через браузер при HTTP-запросах."""

from __future__ import annotations

import json

from parser.browser import Browser, resolve_captcha_if_present
from parser.cookies import load_cookies_from_db
from parser.database import Database
from parser.hh_client import resolve_hh_base_url
from parser.logger import Logger
from parser.settings import LOGS_DIR, ensure_logs_dir


async def resolve_captcha_via_browser(
    captcha_url: str,
    *,
    db: Database,
) -> bool:
    """Открывает страницу капчи в Playwright, ждёт решения, сохраняет cookies."""
    ensure_logs_dir()
    browser = await Browser.start(headless=False, logs_dir=LOGS_DIR)
    try:
        cookies = await load_cookies_from_db(db)
        base_url = resolve_hh_base_url(cookies)
        await browser.page.goto(base_url, wait_until="domcontentloaded")
        await browser.add_cookies(cookies)

        Logger.milestone(f"Открываем капчу в браузере: {captcha_url}")
        await browser.page.goto(captcha_url, wait_until="domcontentloaded")

        if not await resolve_captcha_if_present(browser.page):
            return False

        await db.set_cookies(
            json.dumps(await browser.get_cookies(), ensure_ascii=False)
        )
        Logger.success("Капча решена, cookies обновлены")
        return True
    finally:
        await browser.close()
