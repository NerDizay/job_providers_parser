"""Навигация к странице вакансии"""

from playwright.async_api import Page
from core.selectors import VacancyPageSelectors
from core.delay_manager import DelayManager
from core.error_handler import NavigationError
from utils.formatters import TerminalFormatter


class VacancyNavigator:
    """Навигация к странице вакансии"""
    
    def __init__(self, delay_manager: DelayManager = None):
        self.delay_manager = delay_manager or DelayManager()
    
    async def navigate_to_vacancy(self, page: Page, vacancy_url: str) -> bool:
        """
        Переход на страницу вакансии
        
        Args:
            page: Playwright страница
            vacancy_url: URL вакансии
        
        Returns:
            True если переход успешен
        """
        try:
            TerminalFormatter.print_info(f"URL вакансии: {vacancy_url}")
            
            # Переход на страницу вакансии
            await page.goto(vacancy_url, timeout=15000, wait_until="commit")
            await self.delay_manager.page_load(page)
            
            return True
        
        except Exception as e:
            TerminalFormatter.print_error(f"Ошибка навигации к вакансии: {e}")
            raise NavigationError(f"Не удалось перейти на страницу вакансии: {e}")
    
    async def go_back_to_search(self, page: Page) -> None:
        """
        Возврат на страницу поиска
        
        Args:
            page: Playwright страница
        """
        try:
            TerminalFormatter.print_info("Возвращаемся на страницу поиска...")
            await page.go_back(timeout=15000, wait_until="commit")
            await self.delay_manager.page_load(page)
        
        except Exception as e:
            TerminalFormatter.print_warning(f"Ошибка возврата на страницу поиска: {e}")
