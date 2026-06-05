"""Кастомные исключения и обработчик ошибок"""

from typing import Optional
from utils.formatters import TerminalFormatter


class HHBaseError(Exception):
    """Базовое исключение для hh.ru parser"""
    
    def __init__(self, message: str, recoverable: bool = True):
        super().__init__(message)
        self.message = message
        self.recoverable = recoverable


class AuthError(HHBaseError):
    """Ошибка авторизации"""
    
    def __init__(self, message: str, recoverable: bool = False):
        super().__init__(f"AuthError: {message}", recoverable)


class NavigationError(HHBaseError):
    """Ошибка навигации"""
    
    def __init__(self, message: str, recoverable: bool = True):
        super().__init__(f"NavigationError: {message}", recoverable)


class SelectorError(HHBaseError):
    """Ошибка поиска элемента (селектор не найден)"""
    
    def __init__(self, message: str, recoverable: bool = True):
        super().__init__(f"SelectorError: {message}", recoverable)


class ParsingError(HHBaseError):
    """Ошибка парсинга данных"""
    
    def __init__(self, message: str, recoverable: bool = True):
        super().__init__(f"ParsingError: {message}", recoverable)


class ResponseError(HHBaseError):
    """Ошибка отклика на вакансию"""
    
    def __init__(self, message: str, recoverable: bool = True):
        super().__init__(f"ResponseError: {message}", recoverable)


class RedisError(HHBaseError):
    """Ошибка работы с Redis"""
    
    def __init__(self, message: str, recoverable: bool = True):
        super().__init__(f"RedisError: {message}", recoverable)


class BrowserError(HHBaseError):
    """Ошибка браузера"""
    
    def __init__(self, message: str, recoverable: bool = False):
        super().__init__(f"BrowserError: {message}", recoverable)


class ErrorHandler:
    """
    Глобальный обработчик ошибок
    
    Отвечает за:
    - Логирование ошибок
    - Определение recoverable/non-recoverable ошибок
    - Graceful degradation
    """
    
    @staticmethod
    def handle_error(
        error: Exception,
        context: str = "",
        fallback_value=None,
        reraise: bool = False
    ):
        """
        Обработать ошибку с логированием
        
        Args:
            error: Исключение
            context: Контекст ошибки (где произошла)
            fallback_value: Значение по умолчанию
            reraise: Пробросить исключение дальше
        
        Returns:
            fallback_value если reraise=False
        """
        error_msg = f"{context}: {str(error)}" if context else str(error)
        
        # Определяем тип ошибки
        if isinstance(error, HHBaseError):
            if error.recoverable:
                TerminalFormatter.print_warning(f"⚠️  {error_msg}")
            else:
                TerminalFormatter.print_error(f"❌ {error_msg}")
        else:
            # Неизвестная ошибка - считаем recoverable
            TerminalFormatter.print_warning(f"⚠️  Unexpected error: {error_msg}")
        
        if reraise:
            raise error
        
        return fallback_value
    
    @staticmethod
    def is_recoverable(error: Exception) -> bool:
        """
        Проверить можно ли восстановить после ошибки
        
        Args:
            error: Исключение
        
        Returns:
            True если ошибка recoverable
        """
        if isinstance(error, HHBaseError):
            return error.recoverable
        
        # По умолчанию считаем recoverable
        return True
    
    @staticmethod
    async def safe_execute(func, *args, default=None, context: str = "", **kwargs):
        """
        Безопасное выполнение функции с обработкой ошибок
        
        Args:
            func: Async функция для выполнения
            *args: Позиционные аргументы
            default: Значение по умолчанию при ошибке
            context: Контекст для логирования
            **kwargs: Именованные аргументы
        
        Returns:
            Результат функции или default при ошибке
        """
        try:
            return await func(*args, **kwargs)
        except Exception as e:
            ErrorHandler.handle_error(e, context=context)
            return default
