"""Тесты парсинга страницы поиска"""

import pytest

from parser.browser.vacancy_page import needs_full_description, normalize_description
from parser.steps.step_vacancy_collection import VacancyCollectionStep


def test_parse_vacancies_count_standard() -> None:
    assert VacancyCollectionStep._parse_vacancies_count("Найдено 1 234 вакансии") == 1234


def test_parse_vacancies_count_nbsp() -> None:
    assert VacancyCollectionStep._parse_vacancies_count("Найдена 56\u00a0789 вакансий") == 56789


def test_parse_vacancies_count_resume_recommendations() -> None:
    assert (
        VacancyCollectionStep._parse_vacancies_count(
            "Найдено 412 подходящих вакансий для резюме"
        )
        == 412
    )


def test_parse_vacancies_count_resume_recommendations_singular() -> None:
    assert (
        VacancyCollectionStep._parse_vacancies_count(
            "Найдена 241 подходящая вакансия для резюме"
        )
        == 241
    )


def test_parse_vacancies_count_not_found() -> None:
    assert VacancyCollectionStep._parse_vacancies_count("Поиск вакансий") is None


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("240 000 – 300 000 ₽ за месяц, на руки", True),
        ("от 200 000 руб.", True),
        ("Опыт 3-6 лет", False),
        ("", False),
    ],
)
def test_looks_like_salary(text: str, expected: bool) -> None:
    assert VacancyCollectionStep._looks_like_salary(text) is expected


def test_normalize_text_collapses_whitespace() -> None:
    assert VacancyCollectionStep._normalize_text("240\u00a0000   ₽") == "240 000 ₽"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("", True),
        ("Короткий снипет", True),
        ("A" * 399, True),
        ("A" * 400, False),
        ("Длинный текст без обрезки " + "x" * 500, False),
        ("Обрезанный снипет...", True),
    ],
)
def test_needs_full_description(text: str, expected: bool) -> None:
    assert needs_full_description(text) is expected


def test_normalize_description_preserves_paragraphs() -> None:
    assert normalize_description("  Первая строка\n\n  Вторая строка  ") == (
        "Первая строка\n\nВторая строка"
    )
