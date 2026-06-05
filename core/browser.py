"""Управление браузером Playwright"""

from playwright.async_api import async_playwright, Browser, BrowserContext, Page
from utils.formatters import TerminalFormatter


class BrowserManager:
    """
    Менеджер браузера Playwright
    
    Отвечает за:
    - Запуск и остановку браузера
    - Создание контекста и страниц
    - Управление cookies
    """
    
    def __init__(self):
        """Инициализация менеджера"""
        self.playwright = None
        self.browser: Browser = None
        self.context: BrowserContext = None
        self.page: Page = None
    
    async def start(self, headless: bool = False) -> None:
        """
        Запуск браузера
        
        Args:
            headless: Режим без GUI
            
        Raises:
            Exception: Если браузер не удалось запустить
        """
        try:
            self.playwright = await async_playwright().start()
            self.browser = await self.playwright.chromium.launch(headless=headless)
        except Exception as e:
            TerminalFormatter.print_error(f"Ошибка запуска браузера: {e}")
            raise
    
    async def get_page(self) -> Page:
        """
        Получение страницы (создаёт контекст и страницу при необходимости)
        
        Returns:
            Playwright Page объект
        """
        if self.context is None:
            self.context = await self.browser.new_context()
        
        if self.page is None:
            self.page = await self.context.new_page()
        
        return self.page
    
    async def add_cookies(self, cookies: list) -> None:
        """
        Добавление cookies в контекст
        
        Args:
            cookies: Список cookies
        """
        if self.context is None:
            self.context = await self.browser.new_context()
        
        await self.context.add_cookies(cookies)
    
    async def get_cookies(self) -> list:
        """
        Получение cookies из контекста
        
        Returns:
            Список cookies
        """
        if self.context is None:
            return []
        
        return await self.context.cookies()
    
    async def close(self) -> None:
        """
        Закрытие браузера с proper cleanup
        """
        try:
            if self.page:
                await self.page.close()
                self.page = None
            
            if self.context:
                await self.context.close()
                self.context = None
            
            if self.browser:
                await self.browser.close()
                self.browser = None
            
            if self.playwright:
                await self.playwright.stop()
                self.playwright = None
                
        except Exception as e:
            TerminalFormatter.print_warning(f"Ошибка при закрытии браузера: {e}")
