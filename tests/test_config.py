"""Тесты конфигурации"""

from parser.settings import build_search_url


def test_build_search_url() -> None:
    url = build_search_url()

    assert url.startswith("https://")
    assert "text=" in url or "area=" in url
