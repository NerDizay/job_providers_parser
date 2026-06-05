"""Обработка кнопки 'Откликнуться'"""

from playwright.async_api import Page
from core.selectors import VacancyPageSelectors
from core.delay_manager import DelayManager
from core.error_handler import SelectorError
from utils.formatters import TerminalFormatter


class ResponseButtonHandler:
    """Обработка кнопки отклика на вакансию"""
    
    def __init__(self, delay_manager: DelayManager = None):
        self.delay_manager = delay_manager or DelayManager()
    
    async def find_and_click(self, page: Page) -> bool:
        """
        Поиск и клик кнопки "Откликнуться"
        
        Args:
            page: Playwright страница
        
        Returns:
            True если кнопка найдена и кликнут
        """
        try:
            # Ищем кнопку отклика
            response_btn = page.locator(VacancyPageSelectors.RESPONSE_BUTTON).first
            
            if await response_btn.count() == 0:
                TerminalFormatter.print_warning("Кнопка отклика не найдена")
                return False
            
            # Задержка ПЕРЕД кликом (минимум 500мс)
            await self.delay_manager.short_pause(page)
            
            # Кликаем кнопку
            await response_btn.click()
            TerminalFormatter.print_success("Клик по кнопке отклика выполнен")
            
            # Пауза после клика
            await self.delay_manager.click_action(page)
            
            return True
        
        except Exception as e:
            TerminalFormatter.print_error(f"Ошибка клика кнопки отклика: {e}")
            raise SelectorError(f"Не удалось кликнуть кнопку отклика: {e}")
