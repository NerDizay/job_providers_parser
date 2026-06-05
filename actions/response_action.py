"""Действие 4: Автоматические отклики на вакансии (Orchestrator)"""

import json
from typing import List
from playwright.async_api import Page
from dataclasses import dataclass

from actions.base import BaseAction, ActionResult
from core.redis_client import RedisClient
from core.dialog_handler import DialogHandler
from core.delay_manager import DelayManager
from core.retry_handler import retry
from core.error_handler import ResponseError
from config.settings import ConfigManager
from utils.formatters import TerminalFormatter

from actions.response import (
    VacancyNavigator,
    ResponseButtonHandler,
    CoverLetterHandler,
    QuestionChecker,
    PostClickHandler,
    ResponseVariant
)


@dataclass
class ResponseActionResult:
    """Результат откликов"""
    success: int = 0  # Количество успешных откликов
    errors: int = 0   # Количество ошибок
    total: int = 0    # Общее количество попыток


class ResponseActionNew(BaseAction):
    """Действие 5: Автоматические отклики на вакансии (Orchestrator)"""
    
    def __init__(
        self,
        redis_client: RedisClient,
        config: ConfigManager,
        dialog_handler: DialogHandler,
        delay_manager: DelayManager = None
    ):
        """
        Инициализация действия откликов
        
        Args:
            redis_client: Redis клиент
            config: Менеджер конфигурации
            dialog_handler: Обработчик диалогов
            delay_manager: Менеджер задержек
        """
        self.redis = redis_client
        self.config = config
        self.dialog_handler = dialog_handler
        self.delay_manager = delay_manager or DelayManager()
        
        # Компоненты для откликов
        self.navigator = VacancyNavigator(self.delay_manager)
        self.button_handler = ResponseButtonHandler(self.delay_manager)
        self.cover_letter = CoverLetterHandler(self.config, self.delay_manager)
        self.question_checker = QuestionChecker()
        self.post_click_handler = PostClickHandler(self.delay_manager)
    
    async def execute(self, page: Page, vacancy_ids: List[str]) -> ResponseActionResult:
        """
        Выполнение откликов на вакансии
        
        Args:
            page: Страница с результатами поиска
            vacancy_ids: Список ID вакансий для отклика
            
        Returns:
            ResponseActionResult с результатами
        """
        result = ResponseActionResult(total=len(vacancy_ids))
        
        # Получаем диапазон задержки из delay_manager
        delay_range = self.delay_manager.get_delay('BETWEEN_VACANCIES')
        min_sec = delay_range / 2000  # Примерное min
        max_sec = delay_range / 1000  # Примерное max
        
        TerminalFormatter.print_info(f"Начинаю отклики на {len(vacancy_ids)} вакансий...")
        TerminalFormatter.print_info(f"Задержка между вакансиями: {min_sec:.1f}-{max_sec:.1f} сек (профиль: {self.delay_manager.profile})")
        
        for idx, vacancy_id in enumerate(vacancy_ids, 1):
            TerminalFormatter.print_info(f"\n[{idx}/{len(vacancy_ids)}] Обработка вакансии {vacancy_id}")
            
            try:
                success = await self._process_vacancy(page, vacancy_id, idx, len(vacancy_ids))
                
                if success:
                    result.success += 1
                    TerminalFormatter.print_success(f"✓ Отклик на вакансию {vacancy_id} выполнен")
                    
                    # Обновляем статус в Redis
                    await self._update_vacancy_status(vacancy_id, "responded")
                else:
                    result.errors += 1
                    TerminalFormatter.print_warning(f"✗ Отклик на вакансию {vacancy_id} не выполнен")
                
                # Задержка перед следующей вакансией (кроме последней)
                if idx < len(vacancy_ids):
                    await self.delay_manager.between_vacancies(page)
                
            except Exception as e:
                result.errors += 1
                TerminalFormatter.print_error(f"Ошибка отклика на вакансию {vacancy_id}: {e}")
                await self._update_vacancy_status(vacancy_id, f"error: {str(e)}")
        
        # Итоговая статистика
        TerminalFormatter.print_info("\n" + "=" * 60)
        TerminalFormatter.print_info("Итоги откликов:")
        TerminalFormatter.print_success(f"✓ Успешно: {result.success}")
        TerminalFormatter.print_warning(f"✗ Ошибки: {result.errors}")
        TerminalFormatter.print_info(f"Σ Всего: {result.total}")
        TerminalFormatter.print_info("=" * 60)
        
        return result
    
    @retry(
        max_attempts=2,
        delay=1.0,
        backoff=2.0,
        exceptions=(ResponseError, Exception),
        circuit_breaker_name="vacancy_response"
    )
    async def _process_vacancy(self, page: Page, vacancy_id: str, current_idx: int = 1, total_count: int = 1) -> bool:
        """
        Отклик на одну вакансию (делегирование компонентам)
        
        Args:
            page: Страница с поиском
            vacancy_id: ID вакансии
            
        Returns:
            True если отклик успешен
        """
        try:
            # Получаем URL кнопки отклика из Redis
            vacancy_data = await self.redis.get(f"vacancy:{vacancy_id}")
            if not vacancy_data:
                TerminalFormatter.print_warning(f"Данные вакансии {vacancy_id} не найдены в Redis")
                return False
            
            vacancy = json.loads(vacancy_data)
            vacancy_url = vacancy.get("url", "")
            
            if not vacancy_url:
                TerminalFormatter.print_warning(f"URL вакансии {vacancy_id} не найден")
                return False
            
            # Шаг 1: Навигация к вакансии
            await self.navigator.navigate_to_vacancy(page, vacancy_url)
            
            # Шаг 2: Клик кнопки "Откликнуться"
            button_clicked = await self.button_handler.find_and_click(page)
            if not button_clicked:
                await self.navigator.go_back_to_search(page)
                return False
            
            # Шаг 3: Определяем вариант после клика
            variant = await self.post_click_handler.detect_variant(page)
            TerminalFormatter.print_info(f"📋 Вариант после клика: {variant.value}")
            
            # Шаг 4: Обрабатываем вариант
            success = await self.post_click_handler.handle_variant(
                page,
                variant,
                cover_letter_text=self.config.default_cover_letter
            )
            
            if not success:
                TerminalFormatter.print_warning(f"✗ Отклик не выполнен (вариант: {variant.value})")
            
            # Возвращаемся на страницу поиска
            await self.navigator.go_back_to_search(page)
            
            return success
            
        except Exception as e:
            TerminalFormatter.print_error(f"Ошибка в _process_vacancy: {e}")
            raise ResponseError(f"Не удалось обработать вакансию {vacancy_id}: {e}")
    
    async def _update_vacancy_status(self, vacancy_id: str, status: str) -> None:
        """
        Обновление статуса вакансии в Redis
        
        Args:
            vacancy_id: ID вакансии
            status: Новый статус
        """
        try:
            vacancy_data = await self.redis.get(f"vacancy:{vacancy_id}")
            if vacancy_data:
                vacancy = json.loads(vacancy_data)
                vacancy["responded"] = status
                vacancy["responded_at"] = {"timestamp": "now"}
                
                await self.redis.set(
                    f"vacancy:{vacancy_id}",
                    json.dumps(vacancy, ensure_ascii=False),
                    ttl=3600
                )
                TerminalFormatter.print_info(f"Статус вакансии {vacancy_id} обновлён: {status}")
            else:
                TerminalFormatter.print_warning(f"Вакансия {vacancy_id} не найдена в Redis для обновления статуса")
        except Exception as e:
            TerminalFormatter.print_warning(f"Ошибка обновления статуса: {e}")
