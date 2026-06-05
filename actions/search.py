"""Действие 2: Навигация к странице поиска вакансий"""

from dataclasses import dataclass
from playwright.async_api import Page

from actions.base import BaseAction, ActionResult
from config.settings import ConfigManager
from utils.formatters import TerminalFormatter
from core.selectors import SearchPageSelectors
from core.retry_handler import retry
from core.delay_manager import DelayManager
from core.error_handler import NavigationError


@dataclass
class SearchResult:
    """Результат навигации к поиску"""
    success: bool
    page: Page = None
    search_url: str = None
    error: str = None


class SearchAction(BaseAction):
    """Действие 2: Навигация к странице поиска вакансий"""
    
    def __init__(self, config: ConfigManager, delay_manager: DelayManager = None):
        """
        Инициализация действия поиска
        
        Args:
            config: Менеджер конфигурации
            delay_manager: Менеджер задержек
        """
        self.config = config
        self.delay_manager = delay_manager or DelayManager()
    
    @retry(
        max_attempts=3,
        delay=1.0,
        backoff=2.0,
        exceptions=(NavigationError, Exception),
        circuit_breaker_name="search_navigation"
    )
    async def execute(self, page: Page) -> SearchResult:
        """
        Переход на страницу поиска с параметрами
        
        Args:
            page: Playwright страница
            
        Returns:
            SearchResult с результатом
        """
        try:
            # Формирование URL поиска из конфига
            search_url = self.config.build_search_url()
            
            # Переход на страницу
            await page.goto(search_url, timeout=15000, wait_until="commit")
            await self.delay_manager.page_load(page)
            
            TerminalFormatter.print_info(f"Переход на страницу поиска: {search_url}")
            
            return SearchResult(success=True, page=page, search_url=search_url)
        
        except Exception as e:
            TerminalFormatter.print_error(f"Ошибка перехода к поиску: {e}")
            raise NavigationError(f"Не удалось перейти на страницу поиска: {e}")
