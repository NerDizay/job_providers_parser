"""Тесты DTO вакансии"""

from parser.dto import Vacancy


def test_vacancy_defaults() -> None:
    vacancy = Vacancy(
        id="123",
        title="Developer",
        company="ACME",
        description="",
        url="https://hh.ru/vacancy/123",
    )
    assert vacancy.id == "123"
    assert vacancy.url == "https://hh.ru/vacancy/123"
    assert vacancy.salary is None
    assert vacancy.responded is None
    assert vacancy.responded_at is None
