"""Обработка модальных окон и диалогов hh.ru"""

from playwright.async_api import Page
from utils.formatters import TerminalFormatter


class DialogHandler:
    """
    Обработчик модальных окон hh.ru
    
    Отвечает за:
    - Окно подтверждения страны
    - Окно сопроводительного письма
    - Другие диалоги
    """
    
    async def handle_country_confirmation(self, page: Page) -> bool:
        """
        Обработка модального окна подтверждения страны
        "Вы откликаетесь в другой стране" - нужно подтвердить
        
        Args:
            page: Текущая страница
            
        Returns:
            True если окно найдено и обработано, False если окна нет
        """
        try:
            # Ищем текст о стране в модальном окне
            country_dialog = page.locator(
                '[data-qa="country-confirmation"], '
                'text="откликаетесь в другой стране"'
            ).first
            
            if await country_dialog.count() == 0:
                return False
            
            TerminalFormatter.print_warning("⚠️  Найдено окно подтверждения страны!")
            
            # Ищем кнопку подтверждения
            confirm_btn = page.locator(
                'button:has-text("Всё равно откликнуться"), '
                'button:has-text("Да"), '
                'button:has-text("Подтвердить"), '
                'button:has-text("Продолжить")'
            ).first
            
            if await confirm_btn.count() > 0:
                await confirm_btn.click()
                await page.wait_for_timeout(1500)
                TerminalFormatter.print_success("Страна подтверждена")
                return True
            else:
                TerminalFormatter.print_warning("Кнопка подтверждения страны не найдена")
                return False
                
        except Exception:
            # Окна нет или ошибка - это нормально
            return False
    
    async def handle_cover_letter_dialog(self, page: Page) -> bool:
        """
        Обработка диалога с сопроводительным письмом
        
        Args:
            page: Текущая страница
            
        Returns:
            True если диалог обработан, False если нет
        """
        try:
            # Сначала проверяем окно подтверждения страны
            await self.handle_country_confirmation(page)
            
            # Ищем кнопку отправки
            submit_btn = page.locator(
                'button:has-text("Откликнуться"), '
                'button:has-text("Отправить")'
            ).first
            
            if await submit_btn.count() == 0:
                return False
            
            # Здесь можно добавить ввод сопроводительного письма
            # cover_letter = page.locator('[data-qa="cover-letter"]')
            # if await cover_letter.count() > 0:
            #     await cover_letter.fill("Здравствуйте! Меня заинтересовала ваша вакансия...")
            
            await submit_btn.click()
            await page.wait_for_timeout(2000)
            TerminalFormatter.print_success("Сопроводительное письмо отправлено")
            return True
            
        except Exception as e:
            TerminalFormatter.print_warning(f"⚠️  Ошибка обработки диалога: {e}")
            return False
    
    async def handle_all_dialogs(self, page: Page) -> None:
        """
        Обработка всех возможных диалогов
        
        Args:
            page: Текущая страница
        """
        # Обработка в правильном порядке:
        # 1. Сначала страна (может блокировать другие элементы)
        await self.handle_country_confirmation(page)
        
        # 2. Потом сопроводительное письмо
        await self.handle_cover_letter_dialog(page)
