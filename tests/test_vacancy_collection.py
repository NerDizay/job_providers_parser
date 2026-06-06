"""Тесты парсинга страницы поиска"""

from parser.steps.step_vacancy_collection import VacancyCollectionStep


def test_parse_vacancies_count_standard() -> None:
    assert VacancyCollectionStep._parse_vacancies_count("Найдено 1 234 вакансии") == 1234


def test_parse_vacancies_count_nbsp() -> None:
    assert VacancyCollectionStep._parse_vacancies_count("Найдена 56\u00a0789 вакансий") == 56789


def test_parse_vacancies_count_not_found() -> None:
    assert VacancyCollectionStep._parse_vacancies_count("Поиск вакансий") is None
