"""Шаг: переход на страницу поиска вакансий"""

from parser.browser import resolve_captcha_if_present
from parser.errors import RunError
from parser.logger import Logger
from parser.settings import build_search_url
from parser.steps.base import Step


class GotoSearchPageStep(Step):
    async def run(self) -> None:
        search_url = build_search_url()
        Logger.debug(f"URL поиска: {search_url}")

        await self.ctx.page_humanizer.navigate(
            self.ctx.page,
            url=search_url,
            save_name="search_navigation",
        )

        if not await resolve_captcha_if_present(self.ctx.page):
            raise RunError("Капча не решена")
