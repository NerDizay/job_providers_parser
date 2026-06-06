import pytest

from parser.cookies import parse_stored_cookies
from parser.errors import RunError


def test_parse_stored_cookies_valid() -> None:
    raw = '[{"name": "token", "value": "abc", "url": "https://hh.ru/"}]'
    cookies = parse_stored_cookies(raw)
    assert len(cookies) == 1
    assert cookies[0]["name"] == "token"


@pytest.mark.parametrize(
    ("cookies_data", "message"),
    [
        (None, "Cookies не найдены"),
        ("", "Cookies не найдены"),
        ("[]", "Cookies пусты"),
        ('{"name": "x"}', "JSON-массивом"),
    ],
)
def test_parse_stored_cookies_invalid(cookies_data: str | None, message: str) -> None:
    with pytest.raises(RunError, match=message):
        parse_stored_cookies(cookies_data)
