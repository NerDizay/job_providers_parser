"""Оркестратор сценариев парсинга hh.ru (State Machine)"""

import asyncio
import traceback
from typing import Optional

from .context import ScenarioContext
from .states import (
    ScenarioState,
    IdleState,
    CompleteState,
    ErrorState
)
from utils.formatters import TerminalFormatter


class ScenarioOrchestrator:
    """
    Оркестратор сценариев парсинга hh.ru (State Machine)
    
    Отвечает за:
    - Управление state machine
    - Координацию выполнения действий
    - Управление ресурсами (браузер, Redis)
    - Обработку ошибок
    - Статистику выполнения
    """
    
    def __init__(self):
        """Инициализация оркестратора"""
        self.ctx = ScenarioContext()
    
    async def run_scenario_1(
        self,
        use_cookies: bool = False,
        do_clicks: bool = False
    ) -> None:
        """
        Сценарий 1: Полный цикл парсинга + опционально отклики
        
        Args:
            use_cookies: Использовать сохранённые cookies
            do_clicks: Выполнять автоматические отклики
        """
        TerminalFormatter.print_info("=" * 60)
        TerminalFormatter.print_info("Сценарий 1: Полный цикл парсинга hh.ru")
        if do_clicks:
            TerminalFormatter.print_info("Режим: Парсинг + Отклики (--click)")
        TerminalFormatter.print_info("=" * 60)
        
        # Устанавливаем параметры в контекст
        self.ctx.use_cookies = use_cookies
        self.ctx.do_clicks = do_clicks
        
        # Запускаем state machine
        await self._run_state_machine()
        
        # Cleanup ресурсов
        await self._cleanup()
    
    async def _run_state_machine(self) -> None:
        """Запуск state machine"""
        current_state: Optional[ScenarioState] = IdleState()
        
        try:
            while current_state is not None:
                # Enter state
                await current_state.on_enter(self.ctx)
                
                # Execute state
                next_state = await current_state.execute(self.ctx)
                
                # Exit state
                await current_state.on_exit(self.ctx)
                
                # Переход к следующему состоянию
                current_state = next_state
                
                # Короткая пауза между состояниями
                if current_state is not None:
                    await asyncio.sleep(0.5)
        
        except Exception as e:
            TerminalFormatter.print_error(f"Критическая ошибка в state machine: {e}")
            traceback.print_exc()
            
            # Переходим в состояние ошибки
            error_state = ErrorState(str(e))
            await error_state.on_enter(self.ctx)
            await error_state.execute(self.ctx)
        
        finally:
            # Финальная пауза для просмотра результатов
            if self.ctx.error_message is None:
                TerminalFormatter.print_info("\nБраузер будет открыт ещё 3 секунды...")
                await asyncio.sleep(3)
    
    async def _cleanup(self) -> None:
        """Закрытие ресурсов"""
        TerminalFormatter.print_info("\nЗавершение работы...")
        
        if self.ctx.redis:
            await self.ctx.redis.close()
        
        if self.ctx.browser:
            await self.ctx.browser.close()
        
        TerminalFormatter.print_success("Готово!")
