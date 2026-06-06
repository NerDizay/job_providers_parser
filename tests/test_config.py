"""Тесты конфигурации"""

from parser.search import DEFAULT_COVER_LETTER, Experience, SearchConfig, build_search_url


def test_build_search_url() -> None:
    config = SearchConfig(
        text="Python",
        excluded_text="Java",
        salary="200000",
        experience=[Experience.BETWEEN_3_AND_6.value],
        search_fields=["name", "company_name", "description"],
        cover_letter=DEFAULT_COVER_LETTER,
    )
    url = build_search_url(config)

    assert url.startswith("https://")
    assert "text=Python" in url
    assert "search_field=name" in url
