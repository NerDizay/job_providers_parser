"""State Pattern для управления сценариями"""

from abc import ABC, abstractmethod
from typing import Optional

from orchestrator.context import ScenarioContext
from utils.formatters import TerminalFormatter


class ScenarioState(ABC):
    """Базовый класс состояния сценария"""
    
    def __init__(self, name: str):
        self.name = name
    
    @abstractmethod
    async def execute(self, ctx: ScenarioContext) -> Optional['ScenarioState']:
        """
        Выполнение состояния
        
        Args:
            ctx: Контекст сценария
        
        Returns:
            Следующее состояние или None если завершено
        """
        pass
    
    async def on_enter(self, ctx: ScenarioContext) -> None:
        """Вызывается при входе в состояние"""
        ctx.current_state = self.name
        TerminalFormatter.print_info(f"\n>>> Состояние: {self.name}")
    
    async def on_exit(self, ctx: ScenarioContext) -> None:
        """Вызывается при выходе из состояния"""
        pass


class IdleState(ScenarioState):
    """Начальное состояние"""
    
    def __init__(self):
        super().__init__("Idle")
    
    async def execute(self, ctx: ScenarioContext) -> Optional['ScenarioState']:
        """Переход к инициализации ресурсов"""
        return InitState()


class InitState(ScenarioState):
    """Состояние инициализации ресурсов"""
    
    def __init__(self):
        super().__init__("Init")
    
    async def execute(self, ctx: ScenarioContext) -> Optional['ScenarioState']:
        """Инициализация браузера и Redis"""
        from config.settings import ConfigManager
        from core.browser import BrowserManager
        from core.redis_client import RedisClient
        from core.delay_manager import DelayManager
        
        config = ConfigManager()
        config.validate_credentials()
        
        # Инициализация браузера
        TerminalFormatter.print_info("Запуск браузера...")
        ctx.browser = BrowserManager()
        await ctx.browser.start(headless=config.browser_headless)
        ctx.page = await ctx.browser.get_page()
        ctx.context = ctx.browser.context
        
        # Инициализация Redis
        TerminalFormatter.print_info("Подключение к Redis...")
        ctx.redis = RedisClient(
            host=config.redis_host,
            port=config.redis_port,
            password=config.redis_password if config.redis_password else None,
            default_ttl=config.redis_default_ttl
        )
        await ctx.redis.connect()
        TerminalFormatter.print_success("Подключено к Redis")
        
        # Менеджер задержек
        ctx.delay_manager = DelayManager()
        
        return AuthState(ctx.use_cookies)


class AuthState(ScenarioState):
    """Состояние авторизации"""
    
    def __init__(self, use_cookies: bool):
        super().__init__("Auth")
        self.use_cookies = use_cookies
    
    async def execute(self, ctx: ScenarioContext) -> Optional['ScenarioState']:
        """Выполнение авторизации"""
        from actions.auth import AuthAction
        from config.settings import ConfigManager
        
        TerminalFormatter.print_info("=" * 60)
        TerminalFormatter.print_info("Действие 1: Авторизация")
        TerminalFormatter.print_info("=" * 60)
        
        config = ConfigManager()
        auth = AuthAction(ctx.browser, config, ctx.delay_manager)
        auth_result = await auth.execute(use_cookies=self.use_cookies)
        
        if not auth_result.success:
            TerminalFormatter.print_error(f"Ошибка авторизации: {auth_result.error}")
            return ErrorState(f"Auth failed: {auth_result.error}")
        
        # Обновляем страницу из результата
        ctx.page = auth_result.page
        ctx.context = auth_result.context
        
        return SearchState()


class SearchState(ScenarioState):
    """Состояние навигации к поиску"""
    
    def __init__(self):
        super().__init__("Search")
    
    async def execute(self, ctx: ScenarioContext) -> Optional['ScenarioState']:
        """Навигация к странице поиска"""
        from actions.search import SearchAction
        from config.settings import ConfigManager
        from core.captcha_checker import is_captcha_present
        
        TerminalFormatter.print_info("=" * 60)
        TerminalFormatter.print_info("Действие 2: Навигация к поиску вакансий")
        TerminalFormatter.print_info("=" * 60)
        
        config = ConfigManager()
        search = SearchAction(config, ctx.delay_manager)
        search_result = await search.execute(ctx.page)
        
        if not search_result.success:
            TerminalFormatter.print_error(f"Ошибка навигации: {search_result.error}")
            return ErrorState(f"Search failed: {search_result.error}")
        
        ctx.page = search_result.page
        
        # Проверка на капчу
        if await is_captcha_present(ctx.page):
            TerminalFormatter.print_error("❌ Капча обнаружена после поиска!")
            TerminalFormatter.print_info("⏸️  ОЖИДАНИЕ: Реши капчу вручную в браузере...")
            TerminalFormatter.print_info("💡 Затем нажми Enter в терминале для продолжения")
            
            # Ждем подтверждения от пользователя
            input("Нажми Enter когда капча решена...")
            
            # Повторно проверяем что капчи больше нет
            if await is_captcha_present(ctx.page):
                return ErrorState("Капча не решена")
            
            TerminalFormatter.print_success("✅ Капча решена, продолжаем...")
        
        return CollectionState()


class CollectionState(ScenarioState):
    """Состояние сбора вакансий"""
    
    def __init__(self):
        super().__init__("Collection")
    
    async def execute(self, ctx: ScenarioContext) -> Optional['ScenarioState']:
        """Сбор вакансий"""
        from actions.vacancy_collector import VacancyCollectorAction
        from config.settings import ConfigManager
        
        TerminalFormatter.print_info("=" * 60)
        TerminalFormatter.print_info("Действие 3: Сбор вакансий")
        TerminalFormatter.print_info("=" * 60)
        
        config = ConfigManager()
        collector = VacancyCollectorAction(ctx.redis, config, ctx.delay_manager)
        collection_result = await collector.execute(ctx.page)
        
        if not collection_result.success:
            TerminalFormatter.print_error(f"Ошибка сбора вакансий: {collection_result.error}")
            return ErrorState(f"Collection failed: {collection_result.error}")
        
        # Сохраняем результаты в контекст
        ctx.vacancy_ids = collection_result.vacancy_ids
        ctx.vacancies_count = collection_result.vacancies_count
        ctx.collected_count = collection_result.collected_count
        
        return ResponseState() if ctx.do_clicks else CompleteState()


class ResponseState(ScenarioState):
    """Состояние откликов на вакансии"""
    
    def __init__(self):
        super().__init__("Response")
    
    async def execute(self, ctx: ScenarioContext) -> Optional['ScenarioState']:
        """Выполнение откликов"""
        from actions.response_action import ResponseActionNew
        from core.dialog_handler import DialogHandler
        from config.settings import ConfigManager
        from core.captcha_checker import is_captcha_present
        
        TerminalFormatter.print_info("=" * 60)
        TerminalFormatter.print_info("Действие 4: Автоматические отклики")
        TerminalFormatter.print_info("=" * 60)
        
        # Проверка на капчу ПЕРЕД откликами
        if await is_captcha_present(ctx.page):
            TerminalFormatter.print_error("❌ Капча обнаружена перед откликами!")
            TerminalFormatter.print_info("⏸️  ОЖИДАНИЕ: Реши капчу вручную в браузере...")
            TerminalFormatter.print_info("💡 Затем нажми Enter в терминале для продолжения")
            
            input("Нажми Enter когда капча решена...")
            
            if await is_captcha_present(ctx.page):
                return ErrorState("Капча не решена")
            
            TerminalFormatter.print_success("✅ Капча решена, продолжаем...")
        
        config = ConfigManager()
        dialog_handler = DialogHandler()
        response = ResponseActionNew(ctx.redis, config, dialog_handler, ctx.delay_manager)
        
        if ctx.vacancy_ids:
            await response.execute(ctx.page, ctx.vacancy_ids)
            # Статистика будет в response action
        else:
            TerminalFormatter.print_info("Нет вакансий для отклика")
        
        return CompleteState()


class CompleteState(ScenarioState):
    """Состояние завершения"""
    
    def __init__(self):
        super().__init__("Complete")
    
    async def execute(self, ctx: ScenarioContext) -> Optional['ScenarioState']:
        """Завершение сценария"""
        TerminalFormatter.print_info("\n" + "=" * 60)
        TerminalFormatter.print_info("Сценарий 1 завершён")
        TerminalFormatter.print_info("=" * 60)
        TerminalFormatter.print_success(f"Найдено вакансий: {ctx.vacancies_count:,}")
        TerminalFormatter.print_success(f"Собрано вакансий: {ctx.collected_count:,}")
        TerminalFormatter.print_info("Данные сохранены в Redis (TTL: 1 час)")
        
        from config.settings import ConfigManager
        config = ConfigManager()
        TerminalFormatter.print_info(f"Данные сохранены в JSON: {config.vacancies_json_file}")
        
        return None


class ErrorState(ScenarioState):
    """Состояние ошибки"""
    
    def __init__(self, error_message: str):
        super().__init__("Error")
        self.error_message = error_message
    
    async def execute(self, ctx: ScenarioContext) -> Optional['ScenarioState']:
        """Обработка ошибки"""
        TerminalFormatter.print_error(f"Критическая ошибка: {self.error_message}")
        ctx.error_message = self.error_message
        return None  # Завершаем сценарий
