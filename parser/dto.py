"""DTO прогона парсера"""

from dataclasses import dataclass
from typing import Optional


@dataclass
class Vacancy:
    """Данные вакансии hh.ru."""

    id: str
    title: str
    company: str
    description: str
    url: Optional[str] = None
    salary: Optional[str] = None
    responded: Optional[str] = None
    responded_at: Optional[str] = None
