"""Тесты параметров поиска"""

import pytest

from parser.search import (
    DEFAULT_COVER_LETTER,
    Experience,
    SearchConfig,
    build_resume_recommendations_url,
    build_search_url,
    parse_experience,
)


def _sample_config(**overrides) -> SearchConfig:
    defaults = {
        "text": "Python",
        "excluded_text": "",
        "salary": None,
        "experience": [],
        "search_fields": ["name"],
        "cover_letter": DEFAULT_COVER_LETTER,
    }
    defaults.update(overrides)
    return SearchConfig(**defaults)


def test_build_resume_recommendations_url() -> None:
    url = build_resume_recommendations_url(
        "02b3499eff0c2c1dda0039ed1f6d4c66423834",
        search_url="https://novosibirsk.hh.ru/search/vacancy",
    )

    assert url.startswith("https://novosibirsk.hh.ru/search/vacancy?")
    assert "resume=02b3499eff0c2c1dda0039ed1f6d4c66423834" in url
    assert "from=resumelist" in url
    assert "text=" not in url


def test_build_search_url_basic() -> None:
    config = _sample_config(
        excluded_text="Java",
        salary="200000",
        experience=[Experience.BETWEEN_3_AND_6.value],
        search_fields=["name", "description"],
    )
    url = build_search_url(config)

    assert url.startswith("https://hh.ru/search/vacancy?")
    assert "text=Python" in url
    assert "excluded_text=Java" in url
    assert "salary=200000" in url
    assert "experience=between3And6" in url
    assert "search_field=name" in url
    assert "search_field=description" in url
    assert "work_format=REMOTE" in url


def test_build_search_url_without_salary() -> None:
    url = build_search_url(_sample_config())

    assert "salary=" not in url
    assert "experience=" not in url


def test_build_search_url_multiple_experience() -> None:
    config = _sample_config(
        experience=[
            Experience.BETWEEN_1_AND_3.value,
            Experience.BETWEEN_3_AND_6.value,
        ],
    )
    url = build_search_url(config)

    assert "experience=between1And3" in url
    assert "experience=between3And6" in url


def test_parse_experience_csv() -> None:
    assert parse_experience("between3And6,moreThan6") == ["between3And6", "moreThan6"]


def test_parse_experience_invalid() -> None:
    with pytest.raises(ValueError, match="experience"):
        parse_experience("invalid")


def test_search_page_url_sets_zero_based_page() -> None:
    from parser.search import search_page_url

    url = (
        "https://hh.ru/search/vacancy?text=Python&page=0"
        "&work_format=REMOTE&enable_snippets=true"
    )
    assert "page=1" in search_page_url(url, 1)
    assert "page=2" in search_page_url(url, 2)


def test_build_search_config_normalizes_salary() -> None:
    from parser.search import build_search_config

    config = build_search_config(
        text="Python",
        excluded_text="",
        salary="",
        experience="noExperience",
        search_fields="name,company_name",
        cover_letter=DEFAULT_COVER_LETTER,
    )
    assert config.salary is None
    assert config.experience == ["noExperience"]
