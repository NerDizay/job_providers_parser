"""Менеджер задержек с human-like поведением"""

import random
from playwright.async_api import Page
from typing import Optional
from config.settings import DelaySettings


class DelayManager:
    """
    Централизованное управление всеми задержками
    
    Использует DelaySettings для получения диапазонов
    """
    
    def __init__(self, profile: str = 'safe'):
        """
        Args:
            profile: Профиль задержек (fast/normal/safe)
                     Влияет на множитель задержек
        """
        if profile not in ['fast', 'normal', 'safe']:
            raise ValueError(f"Invalid profile: {profile}. Must be 'fast', 'normal' or 'safe'")
        
        self.profile = profile
        
        # Множители для профилей
        self.profile_multipliers = {
            'fast': 0.5,
            'normal': 1.0,
            'safe': 1.5,
        }
    
    def get_delay(self, delay_type: str) -> int:
        """
        Получить случайную задержку для указанного типа
        
        Args:
            delay_type: Тип задержки (PAGE_LOAD, CLICK_ACTION, etc.)
        
        Returns:
            Задержка в миллисекундах
        """
        # Получаем базовый диапазон из настроек
        min_ms, max_ms = DelaySettings.get_range(delay_type)
        
        # Применяем множитель профиля
        multiplier = self.profile_multipliers[self.profile]
        min_ms = int(min_ms * multiplier)
        max_ms = int(max_ms * multiplier)
        
        return random.randint(min_ms, max_ms)
    
    async def wait(self, delay_type: str, page: Optional[Page] = None) -> None:
        """
        Подождать указанную задержку
        
        Args:
            delay_type: Тип задержки
            page: Playwright страница (если None - использует asyncio.sleep)
        """
        delay_ms = self.get_delay(delay_type)
        
        if page:
            await page.wait_for_timeout(delay_ms)
        else:
            import asyncio
            await asyncio.sleep(delay_ms / 1000.0)
    
    async def page_load(self, page: Optional[Page] = None) -> None:
        """Задержка после загрузки страницы"""
        await self.wait('PAGE_LOAD', page)
    
    async def click_action(self, page: Optional[Page] = None) -> None:
        """Задержка после клика"""
        await self.wait('CLICK_ACTION', page)
    
    async def form_fill(self, page: Optional[Page] = None) -> None:
        """Задержка после заполнения формы"""
        await self.wait('FORM_FILL', page)
    
    async def between_vacancies(self, page: Optional[Page] = None) -> None:
        """Задержка между откликами на вакансии"""
        await self.wait('BETWEEN_VACANCIES', page)
    
    async def between_pages(self, page: Optional[Page] = None) -> None:
        """Задержка между страницами пагинации"""
        await self.wait('BETWEEN_PAGES', page)
    
    async def short_pause(self, page: Optional[Page] = None) -> None:
        """Короткая пауза"""
        await self.wait('SHORT_PAUSE', page)
    
    async def long_pause(self, page: Optional[Page] = None) -> None:
        """Длинная пауза"""
        await self.wait('LONG_PAUSE', page)


# Глобальный экземпляр по умолчанию
default_delay_manager = DelayManager(profile='normal')
