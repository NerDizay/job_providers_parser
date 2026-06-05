"""Система повторных попыток (Retry) и Circuit Breaker"""

import asyncio
import time
from functools import wraps
from typing import Optional, Callable, Any
from utils.formatters import TerminalFormatter


class RetryError(Exception):
    """Ошибка после всех повторных попыток"""
    
    def __init__(self, message: str, last_error: Exception, attempts: int):
        super().__init__(message)
        self.last_error = last_error
        self.attempts = attempts


class CircuitBreakerError(Exception):
    """Ошибка: Circuit Breaker открыт"""
    pass


class CircuitBreaker:
    """
    Circuit Breaker паттерн для предотвращения spam при постоянных ошибках
    
    States:
    - CLOSED: Нормальная работа, ошибки считаются
    - OPEN: Операции запрещены, ждём recovery
    - HALF_OPEN: Пробная попытка после recovery timeout
    """
    
    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: int = 60,
        name: str = "default"
    ):
        """
        Args:
            failure_threshold: Количество ошибок до открытия circuit
            recovery_timeout: Время ожидания перед HALF_OPEN (секунды)
            name: Имя circuit breaker для логирования
        """
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.name = name
        
        self.failure_count = 0
        self.last_failure_time = 0
        self.state = "CLOSED"  # CLOSED, OPEN, HALF_OPEN
    
    def _record_failure(self):
        """Записать ошибку"""
        self.failure_count += 1
        self.last_failure_time = time.time()
        
        if self.failure_count >= self.failure_threshold:
            self.state = "OPEN"
            TerminalFormatter.print_warning(
                f"⚡ Circuit Breaker '{self.name}' OPEN после {self.failure_count} ошибок"
            )
    
    def _record_success(self):
        """Записать успех"""
        self.failure_count = 0
        self.state = "CLOSED"
    
    def can_execute(self) -> bool:
        """Проверка можно ли выполнить операцию"""
        if self.state == "CLOSED":
            return True
        
        if self.state == "OPEN":
            # Проверяем прошло ли время recovery
            elapsed = time.time() - self.last_failure_time
            if elapsed >= self.recovery_timeout:
                self.state = "HALF_OPEN"
                TerminalFormatter.print_info(
                    f"🔧 Circuit Breaker '{self.name}' HALF_OPEN (пробная попытка)"
                )
                return True
            return False
        
        # HALF_OPEN - разрешаем одну попытку
        return True
    
    def reset(self):
        """Сброс circuit breaker"""
        self.failure_count = 0
        self.state = "CLOSED"
        self.last_failure_time = 0


# Глобальный registry circuit breakers
_circuit_breakers: dict[str, CircuitBreaker] = {}


def get_circuit_breaker(name: str, **kwargs) -> CircuitBreaker:
    """Получить или создать circuit breaker по имени"""
    if name not in _circuit_breakers:
        _circuit_breakers[name] = CircuitBreaker(name=name, **kwargs)
    return _circuit_breakers[name]


def retry(
    max_attempts: int = 3,
    delay: float = 1.0,
    backoff: float = 2.0,
    exceptions: tuple = (Exception,),
    circuit_breaker_name: Optional[str] = None,
    circuit_breaker_kwargs: Optional[dict] = None
):
    """
    Декоратор для автоматических повторных попыток с exponential backoff
    
    Args:
        max_attempts: Максимальное количество попыток
        delay: Начальная задержка между попытками (секунды)
        backoff: Множитель для exponential backoff
        exceptions: Кортеж исключений для retry
        circuit_breaker_name: Имя circuit breaker (если None - не используется)
        circuit_breaker_kwargs: Параметры для circuit breaker
    
    Example:
        @retry(max_attempts=3, delay=1, backoff=2)
        async def my_function():
            pass
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            cb = None
            if circuit_breaker_name:
                cb_kwargs = circuit_breaker_kwargs or {}
                cb = get_circuit_breaker(circuit_breaker_name, **cb_kwargs)
                
                # Проверяем circuit breaker
                if not cb.can_execute():
                    raise CircuitBreakerError(
                        f"Circuit Breaker '{circuit_breaker_name}' открыт, операция запрещена"
                    )
            
            last_error = None
            current_delay = delay
            
            for attempt in range(1, max_attempts + 1):
                try:
                    result = await func(*args, **kwargs)
                    
                    # Успех - сбрасываем circuit breaker
                    if cb:
                        cb._record_success()
                    
                    if attempt > 1:
                        TerminalFormatter.print_success(
                            f"✓ {func.__name__} успешно после {attempt} попытки"
                        )
                    
                    return result
                
                except exceptions as e:
                    last_error = e
                    
                    # Записываем ошибку в circuit breaker
                    if cb:
                        cb._record_failure()
                    
                    if attempt < max_attempts:
                        TerminalFormatter.print_warning(
                            f"⚠️  {func.__name__} попытка {attempt}/{max_attempts} failed: {e}. "
                            f"Retry через {current_delay:.1f}s..."
                        )
                        await asyncio.sleep(current_delay)
                        current_delay *= backoff
                    else:
                        TerminalFormatter.print_error(
                            f"❌ {func.__name__} failed после {max_attempts} попыток: {e}"
                        )
            
            raise RetryError(
                f"{func.__name__} failed after {max_attempts} attempts",
                last_error,
                max_attempts
            )
        
        return wrapper
    return decorator
