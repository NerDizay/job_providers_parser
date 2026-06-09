"""Режимы сбора вакансий (без зависимостей от steps/database)."""

from enum import Enum


class CollectionMode(str, Enum):
    SEARCH = "search"
    RECOMMENDATIONS = "recommendations"
