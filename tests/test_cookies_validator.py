import pytest
from django.core.exceptions import ValidationError

from admin.hhdata.validators import validate_playwright_cookies


def test_empty_cookies() -> None:
    assert validate_playwright_cookies([]) == []
    assert validate_playwright_cookies(None) == []


def test_valid_cookie_with_url() -> None:
    value = [{"name": "token", "value": "abc", "url": "https://hh.ru/"}]
    assert validate_playwright_cookies(value) == value


def test_valid_cookie_with_domain_path() -> None:
    value = [{"name": "token", "value": "abc", "domain": ".hh.ru", "path": "/"}]
    assert validate_playwright_cookies(value) == value


def test_rejects_non_list() -> None:
    with pytest.raises(ValidationError, match="JSON-массивом"):
        validate_playwright_cookies({"name": "x"})


def test_rejects_missing_name() -> None:
    with pytest.raises(ValidationError, match="name"):
        validate_playwright_cookies([{"value": "abc", "url": "https://hh.ru/"}])


def test_rejects_missing_url_or_domain() -> None:
    with pytest.raises(ValidationError, match="domain \\+ path"):
        validate_playwright_cookies([{"name": "token", "value": "abc"}])
