"""Загрузка cookies из PostgreSQL для Playwright."""

import json
from typing import Any

from parser.database import Database
from parser.errors import RunError


def parse_stored_cookies(cookies_data: str | None) -> list[dict[str, Any]]:
    if not cookies_data:
        raise RunError("Cookies не найдены в PostgreSQL")

    cookies = json.loads(cookies_data)
    if not isinstance(cookies, list):
        raise RunError("Cookies в PostgreSQL должны быть JSON-массивом")
    if not cookies:
        raise RunError("Cookies пусты — сначала выполните авторизацию парсером")

    return cookies


async def load_cookies_from_db(db: Database) -> list[dict[str, Any]]:
    return parse_stored_cookies(await db.get_cookies())
