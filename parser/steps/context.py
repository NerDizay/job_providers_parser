"""Контекст прогона: входные параметры и состояние"""

from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional

from playwright.async_api import Page

from parser.browser import Browser, PageHumanizer, ProfileType
from parser.collection_mode import CollectionMode
from parser.database import Database


class ApplicationErrorStrategy(str, Enum):
    """Поведение при ошибке отклика на одну вакансию."""

    FAIL_FAST = "fail_fast"
    CONTINUE = "continue"


class DescriptionCollectionStrategy(str, Enum):
    """Как собирать описание вакансии при парсинге выдачи."""

    SNIPPET = "snippet"
    FULL = "full"


class ApplicationMode(str, Enum):
    """Как отправлять отклики при --click."""

    HTTP = "http"
    BROWSER = "browser"


@dataclass
class RunOptions:
    """Параметры запуска из main.py и .env"""

    max_pages: int
    headless: bool
    profile: ProfileType

    use_cookies: bool = False
    do_clicks: bool = False
    application_mode: ApplicationMode = ApplicationMode.HTTP
    application_error_strategy: ApplicationErrorStrategy = ApplicationErrorStrategy.CONTINUE
    description_collection: DescriptionCollectionStrategy = DescriptionCollectionStrategy.SNIPPET
    collection_mode: CollectionMode = CollectionMode.SEARCH
    quiet: bool = False


@dataclass
class RunContext:
    """Зависимости и накопленные результаты одного прогона."""

    options: RunOptions
    browser: Browser
    page: Page
    db: Database
    page_humanizer: PageHumanizer

    search_url: str = ""
    vacancy_ids: List[str] = field(default_factory=list)
    vacancies_count: int = 0
    collected_count: int = 0
    new_count: int = 0

    applications_total: int = 0
    applications_ok: int = 0
    applications_failed: int = 0
    applications_skipped: int = 0

    run_errors: List[str] = field(default_factory=list)
