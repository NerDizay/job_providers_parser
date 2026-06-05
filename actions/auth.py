"""Действие 1: Авторизация на hh.ru"""

import json
from dataclasses import dataclass
from playwright.async_api import Page, BrowserContext

from actions.base import BaseAction, ActionResult
from core.browser import BrowserManager
from config.settings import ConfigManager
from utils.anti_detect import random_mouse_move
from utils.formatters import TerminalFormatter
from core.selectors import LoginPageSelectors
from core.retry_handler import retry
from core.delay_manager import DelayManager
from core.error_handler import AuthError


@dataclass
class AuthResult:
    """Результат авторизации"""
    success: bool
    page: Page = None
    context: BrowserContext = None
    error: str = None


class AuthAction(BaseAction):
    """Действие 1: Авторизация на hh.ru"""
    
    def __init__(self, browser_manager: BrowserManager, config: ConfigManager, delay_manager: DelayManager = None):
        """
        Инициализация действия авторизации
        
        Args:
            browser_manager: Менеджер браузера
            config: Менеджер конфигурации
            delay_manager: Менеджер задержек
        """
        self.browser = browser_manager
        self.config = config
        self.delay_manager = delay_manager or DelayManager()
        self.page: Page = None
        self.context: BrowserContext = None
    
    async def execute(self, use_cookies: bool = False) -> AuthResult:
        """
        Выполнение авторизации
        
        Args:
            use_cookies: Использовать сохранённые cookies
            
        Returns:
            AuthResult с результатом
        """
        if use_cookies and self.config.cookies_file.exists():
            return await self._load_cookies()
        else:
            return await self._authenticate()
    
    @retry(
        max_attempts=2,
        delay=2.0,
        backoff=1.5,
        exceptions=(AuthError, Exception),
        circuit_breaker_name="auth_load_cookies"
    )
    async def _load_cookies(self) -> AuthResult:
        """Загрузка cookies из файла"""
        self.page = await self.browser.get_page()
        self.context = self.browser.context
        
        with open(self.config.cookies_file, 'r', encoding='utf-8') as f:
            cookies = json.load(f)
        
        await self.browser.add_cookies(cookies)
        
        # Переход на страницу поиска для проверки cookies
        search_url = self.config.build_search_url()
        await self.page.goto(search_url, timeout=15000, wait_until="commit")
        await self.delay_manager.page_load(self.page)
        
        TerminalFormatter.print_info("Загружены cookies, авторизация пропущена")
        
        return AuthResult(success=True, page=self.page, context=self.context)
    
    @retry(
        max_attempts=2,
        delay=2.0,
        backoff=1.5,
        exceptions=(AuthError, Exception),
        circuit_breaker_name="auth_full"
    )
    async def _authenticate(self) -> AuthResult:
        """Полная авторизация через email/password"""
        self.page = await self.browser.get_page()
        self.context = self.browser.context
        
        try:
            # Переход на страницу логина
            await self.page.goto('https://hh.ru/account/login?role=applicant', timeout=15000, wait_until="commit")
            await self.delay_manager.page_load(self.page)
            
            # Анти-детект: случайные движения мыши
            await random_mouse_move(self.page, count=5)
            
            # Клик "Войти"
            await self.page.click(LoginPageSelectors.LOGIN_BUTTON)
            await self.delay_manager.click_action(self.page)
            
            # Клик "Почта"
            await self.delay_manager.short_pause(self.page)  # Задержка ПЕРЕД кликом
            await self.page.click(LoginPageSelectors.EMAIL_BUTTON)
            await self.delay_manager.short_pause(self.page)
            
            # Ввод email
            await self.delay_manager.short_pause(self.page)  # Задержка ПЕРЕД fill
            await self.page.fill(LoginPageSelectors.EMAIL_INPUT, self.config.hh_email)
            await self.delay_manager.form_fill(self.page)
            
            # Клик "Войти с паролем"
            await self.delay_manager.short_pause(self.page)  # Задержка ПЕРЕД кликом
            await self.page.click(LoginPageSelectors.PASSWORD_LOGIN_BUTTON)
            await self.delay_manager.short_pause(self.page)
            
            # Ввод пароля
            await self.delay_manager.short_pause(self.page)  # Задержка ПЕРЕД fill
            await self.page.fill(LoginPageSelectors.PASSWORD_INPUT, self.config.hh_password)
            await self.delay_manager.form_fill(self.page)
            
            # Клик "Войти"
            await self.delay_manager.short_pause(self.page)  # Задержка ПЕРЕД кликом
            await self.page.click(LoginPageSelectors.SUBMIT_LOGIN)
            await self.delay_manager.long_pause(self.page)
            
            # Сохранение cookies
            cookies = await self.browser.get_cookies()
            with open(self.config.cookies_file, 'w', encoding='utf-8') as f:
                json.dump(cookies, f)
            
            TerminalFormatter.print_success("Cookies сохранены")
            
            return AuthResult(success=True, page=self.page, context=self.context)
        
        except Exception as e:
            TerminalFormatter.print_error(f"Ошибка авторизации: {e}")
            raise AuthError(f"Не удалось авторизоваться: {e}")
