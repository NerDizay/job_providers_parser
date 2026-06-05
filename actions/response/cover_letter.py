"""Обработка сопроводительного письма"""

from playwright.async_api import Page
from core.selectors import VacancyPageSelectors
from core.delay_manager import DelayManager
from config.settings import ConfigManager
from utils.formatters import TerminalFormatter


class CoverLetterHandler:
    """Обработка формы сопроводительного письма"""
    
    def __init__(self, config: ConfigManager, delay_manager: DelayManager = None):
        self.config = config
        self.delay_manager = delay_manager or DelayManager()
    
    async def has_cover_letter_form(self, page: Page) -> bool:
        """
        Проверка наличия формы с сопроводительным письмом
        
        Args:
            page: Текущая страница
        
        Returns:
            True если форма найдена
        """
        try:
            cover_letter_input = page.locator(VacancyPageSelectors.COVER_LETTER_INPUT).first
            submit_button = page.locator(VacancyPageSelectors.SUBMIT_BUTTON).first
            
            has_cover_form = await cover_letter_input.count() > 0 or await submit_button.count() > 0
            
            if has_cover_form:
                TerminalFormatter.print_info("Найдена форма с сопроводительным письмом")
            
            return has_cover_form
        
        except Exception as e:
            TerminalFormatter.print_warning(f"Ошибка проверки формы сопроводительного: {e}")
            return False
    
    async def fill_and_submit(self, page: Page) -> bool:
        """
        Заполнение и отправка сопроводительного письма
        
        Args:
            page: Текущая страница
        
        Returns:
            True если отправка успешна
        """
        try:
            cover_letter_input = page.locator(VacancyPageSelectors.COVER_LETTER_INPUT).first
            submit_button = page.locator(VacancyPageSelectors.SUBMIT_BUTTON).first
            
            # Заполняем сопроводительное письмо (чтобы активировать кнопку)
            if await cover_letter_input.count() > 0:
                default_letter = self.config.default_cover_letter
                TerminalFormatter.print_info(f"Заполняем сопроводительное: '{default_letter}'")
                await self.delay_manager.short_pause(page)  # Задержка ПЕРЕД действием
                await cover_letter_input.click()
                await self.delay_manager.short_pause(page)  # Задержка между click и fill
                await cover_letter_input.fill(default_letter)
                await self.delay_manager.form_fill(page)
            
            # Теперь кнопка должна быть активна - отправляем
            if await submit_button.count() > 0:
                TerminalFormatter.print_info("⏸ Пауза 2 секунды перед отправкой...")
                await self.delay_manager.long_pause(page)
                
                await submit_button.click()
                await self.delay_manager.click_action(page)
                TerminalFormatter.print_success("Сопроводительное отправлено")
                
                return True
            
            return False
        
        except Exception as e:
            TerminalFormatter.print_error(f"Ошибка отправки сопроводительного: {e}")
            return False
