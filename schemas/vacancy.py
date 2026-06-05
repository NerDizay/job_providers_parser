"""Схемы данных для парсера hh.ru"""

from typing import Optional
from pydantic import BaseModel, Field


class VacancySchema(BaseModel):
    """Схема данных вакансии"""
    id: str = Field(..., description="ID вакансии")
    title: str = Field(..., description="Название вакансии")
    company: str = Field(..., description="Название компании")
    description: str = Field(..., description="Описание вакансии")
    response_button_id: Optional[str] = Field(None, description="ID кнопки отклика")
    url: Optional[str] = Field(None, description="URL вакансии")
    salary: Optional[str] = Field(None, description="Зарплата")
    
    class Config:
        json_schema_extra = {
            "example": {
                "id": "12345678",
                "title": "Python Developer",
                "company": "ООО Компания",
                "description": "Разработка веб-приложений...",
                "response_button_id": "vacancy-response-btn",
                "url": "https://hh.ru/vacancy/12345678",
                "salary": "от 100 000 руб."
            }
        }
