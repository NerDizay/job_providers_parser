"""Менеджер конфигурации - единый источник настроек"""

import json
import os
import time
import asyncio
from pathlib import Path
from typing import Dict, Any, Optional, Callable
from functools import wraps
from dotenv import load_dotenv


class DelaySettings:
    """
    Централизованные настройки задержек для anti-detect

    Все задержки в миллисекундах
    Можно менять через .env или напрямую в коде
    """

    # Минимальная задержка между ЛЮБЫМИ действиями (мс)
    MIN_ACTION_DELAY = int(os.getenv('MIN_ACTION_DELAY', '2000'))

    # Загрузка страниц
    PAGE_LOAD_MIN = int(os.getenv('PAGE_LOAD_MIN', '5000'))
    PAGE_LOAD_MAX = int(os.getenv('PAGE_LOAD_MAX', '10000'))

    # Клики и действия
    CLICK_ACTION_MIN = int(os.getenv('CLICK_ACTION_MIN', '2000'))
    CLICK_ACTION_MAX = int(os.getenv('CLICK_ACTION_MAX', '4000'))

    # Заполнение форм
    FORM_FILL_MIN = int(os.getenv('FORM_FILL_MIN', '3000'))
    FORM_FILL_MAX = int(os.getenv('FORM_FILL_MAX', '6000'))

    # Между вакансиями (отклики)
    BETWEEN_VACANCIES_MIN = int(os.getenv('BETWEEN_VACANCIES_MIN', '15000'))
    BETWEEN_VACANCIES_MAX = int(os.getenv('BETWEEN_VACANCIES_MAX', '30000'))

    # Между страницами пагинации
    BETWEEN_PAGES_MIN = int(os.getenv('BETWEEN_PAGES_MIN', '6000'))
    BETWEEN_PAGES_MAX = int(os.getenv('BETWEEN_PAGES_MAX', '12000'))

    # Короткая пауза
    SHORT_PAUSE_MIN = int(os.getenv('SHORT_PAUSE_MIN', '1500'))
    SHORT_PAUSE_MAX = int(os.getenv('SHORT_PAUSE_MAX', '3000'))

    # Длинная пауза
    LONG_PAUSE_MIN = int(os.getenv('LONG_PAUSE_MIN', '6000'))
    LONG_PAUSE_MAX = int(os.getenv('LONG_PAUSE_MAX', '12000'))

    # Таймауты ожидания элементов
    WAIT_FOR_ELEMENT_MIN = int(os.getenv('WAIT_FOR_ELEMENT_MIN', '5000'))
    WAIT_FOR_ELEMENT_MAX = int(os.getenv('WAIT_FOR_ELEMENT_MAX', '10000'))

    @classmethod
    def get_range(cls, delay_type: str) -> tuple[int, int]:
        """
        Получить диапазон задержки по типу

        Args:
            delay_type: Тип задержки

        Returns:
            Кортеж (min, max) в миллисекундах
        """
        ranges = {
            'PAGE_LOAD': (cls.PAGE_LOAD_MIN, cls.PAGE_LOAD_MAX),
            'CLICK_ACTION': (cls.CLICK_ACTION_MIN, cls.CLICK_ACTION_MAX),
            'FORM_FILL': (cls.FORM_FILL_MIN, cls.FORM_FILL_MAX),
            'BETWEEN_VACANCIES': (cls.BETWEEN_VACANCIES_MIN, cls.BETWEEN_VACANCIES_MAX),
            'BETWEEN_PAGES': (cls.BETWEEN_PAGES_MIN, cls.BETWEEN_PAGES_MAX),
            'SHORT_PAUSE': (cls.SHORT_PAUSE_MIN, cls.SHORT_PAUSE_MAX),
            'LONG_PAUSE': (cls.LONG_PAUSE_MIN, cls.LONG_PAUSE_MAX),
            'WAIT_FOR_ELEMENT': (cls.WAIT_FOR_ELEMENT_MIN, cls.WAIT_FOR_ELEMENT_MAX),
        }

        if delay_type not in ranges:
            raise ValueError(f"Unknown delay type: {delay_type}")

        return ranges[delay_type]


def with_min_delay(delay_ms: int = None):
    """
    Декоратор для добавления минимальной задержки ПЕРЕД выполнением функции

    Args:
        delay_ms: Задержка в миллисекундах (по умолчанию = DelaySettings.MIN_ACTION_DELAY)

    Usage:
        @with_min_delay(2000)
        async def click_button():
            await button.click()
    """
    if delay_ms is None:
        delay_ms = DelaySettings.MIN_ACTION_DELAY

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # Задержка ПЕРЕД выполнением
            await asyncio.sleep(delay_ms / 1000.0)

            # Выполнение функции
            result = await func(*args, **kwargs)

            return result
        return wrapper
    return decorator


class ConfigManager:
    """
    Централизованный менеджер конфигурации

    Отвечает за:
    - Загрузку .env переменных
    - Чтение JSON конфигов
    - Предоставление типизированных настроек
    """

    def __init__(self, base_dir: Optional[Path] = None):
        """
        Инициализация менеджера конфигурации

        Args:
            base_dir: Базовая директория проекта (по умолчанию = директория этого файла)
        """
        self.base_dir = base_dir or Path(__file__).parent.parent
        self._load_env()
        self._search_config = self._load_json('search_config.json')
        self._cover_letter_config = self._load_json('cover_letter.json')

    def _load_env(self) -> None:
        """Загрузка переменных окружения из .env"""
        env_file = self.base_dir / '.env'
        if env_file.exists():
            load_dotenv(env_file)

    def _load_json(self, filename: str) -> Dict[str, Any]:
        """Загрузка JSON конфига"""
        filepath = self.base_dir / filename
        if not filepath.exists():
            raise FileNotFoundError(f"Config file not found: {filepath}")

        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)

    @property
    def hh_email(self) -> Optional[str]:
        """Email для авторизации на hh.ru"""
        return os.getenv('HH_EMAIL')

    @property
    def hh_password(self) -> Optional[str]:
        """Пароль для авторизации на hh.ru"""
        return os.getenv('HH_PASSWORD')

    @property
    def redis_host(self) -> str:
        """Хост Redis"""
        return os.getenv('REDIS_HOST', 'localhost')

    @property
    def redis_port(self) -> int:
        """Порт Redis"""
        return int(os.getenv('REDIS_PORT', '6379'))

    @property
    def redis_password(self) -> Optional[str]:
        """Пароль Redis"""
        password = os.getenv('REDIS_PASSWORD')
        return password if password else None

    @property
    def redis_default_ttl(self) -> int:
        """TTL по умолчанию для Redis (секунды)"""
        return int(os.getenv('REDIS_DEFAULT_TTL', '3600'))

    @property
    def search_config(self) -> Dict[str, Any]:
        """Конфигурация поиска вакансий"""
        return self._search_config

    @property
    def default_cover_letter(self) -> str:
        """Текст сопроводительного письма по умолчанию"""
        return self._cover_letter_config.get('default_cover_letter', '.')

    def build_search_url(self) -> str:
        """
        Построение полного URL для поиска вакансий

        Returns:
            Полный URL с параметрами
        """
        config = self.search_config
        base_url = config['search_url']
        params = config['params']
        search_fields = config.get('search_fields', [])

        # Формируем query string
        query_parts = [f"{k}={v}" for k, v in params.items()]
        query_parts.extend([f"search_field={field}" for field in search_fields])

        return f"{base_url}?{'&'.join(query_parts)}"

    @property
    def cookies_file(self) -> Path:
        """Путь к файлу cookies"""
        return self.base_dir / 'cookies.json'

    @property
    def data_dir(self) -> Path:
        """Директория для сохранения данных"""
        return self.base_dir / 'data'

    @property
    def vacancies_json_file(self) -> Path:
        """Путь к JSON файлу с вакансиями"""
        return self.data_dir / 'vacancies.json'

    def ensure_data_dir(self) -> None:
        """Создание директории data если не существует"""
        self.data_dir.mkdir(exist_ok=True)

    @property
    def max_pages(self) -> int:
        """Максимальное количество страниц для парсинга"""
        return int(os.getenv('MAX_PAGES', '1'))

    @property
    def min_response_delay(self) -> int:
        """Минимальная задержка между откликами (мс)"""
        return int(os.getenv('MIN_RESPONSE_DELAY', '5000'))

    @property
    def max_response_delay(self) -> int:
        """Максимальная задержка между откликами (мс)"""
        return int(os.getenv('MAX_RESPONSE_DELAY', '15000'))

    @property
    def browser_headless(self) -> bool:
        """Режим headless для браузера"""
        return os.getenv('BROWSER_HEADLESS', 'false').lower() == 'true'

    def validate_credentials(self) -> None:
        """
        Валидация критичных настроек

        Raises:
            ValueError: Если отсутствуют обязательные настройки
        """
        errors = []

        if not self.hh_email:
            errors.append("HH_EMAIL не установлен в .env")

        if not self.hh_password:
            errors.append("HH_PASSWORD не установлен в .env")

        if errors:
            raise ValueError(
                f"Отсутствуют обязательные настройки:\n" +
                "\n".join(f"  - {error}" for error in errors)
            )
