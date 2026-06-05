from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass
class ActionResult:
    """Результат выполнения действия"""
    success: bool
    data: Any = None
    error: str = None


class BaseAction(ABC):
    """Базовый класс для всех действий"""
    
    @abstractmethod
    async def execute(self, **kwargs) -> ActionResult:
        """Выполнение действия"""
        pass
    
    async def validate(self) -> bool:
        """Проверка готовности действия"""
        return True
