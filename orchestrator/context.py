"""Контекст сценария для передачи данных между состояниями"""

from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from playwright.async_api import Page, BrowserContext

from core.browser import BrowserManager
from core.redis_client import RedisClient
from core.delay_manager import DelayManager


@dataclass
class ScenarioContext:
    """
    Контекст сценария - централизованное хранилище данных
    
    Отвечает за:
    - Хранение ресурсов (browser, page, redis)
    - Передачу данных между состояниями
    - Статистику выполнения
    """
    
    # Ресурсы
    browser: Optional[BrowserManager] = None
    page: Optional[Page] = None
    context: Optional[BrowserContext] = None
    redis: Optional[RedisClient] = None
    delay_manager: Optional[DelayManager] = None
    
    # Данные сценария
    use_cookies: bool = False
    do_clicks: bool = False
    
    # Результаты
    vacancy_ids: List[str] = field(default_factory=list)
    vacancies_count: int = 0
    collected_count: int = 0
    response_success: int = 0
    response_errors: int = 0
    
    # Метаданные
    current_state: str = "idle"
    error_message: Optional[str] = None
    
    def has_resources(self) -> bool:
        """Проверка наличия всех ресурсов"""
        return all([
            self.browser,
            self.page,
            self.redis,
            self.delay_manager
        ])
    
    def reset_results(self) -> None:
        """Сброс результатов"""
        self.vacancy_ids = []
        self.vacancies_count = 0
        self.collected_count = 0
        self.response_success = 0
        self.response_errors = 0
        self.error_message = None
