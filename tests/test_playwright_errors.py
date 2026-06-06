"""Тесты обработки ошибок Playwright."""

from parser.browser.playwright_errors import is_browser_closed_error
from parser.errors import BrowserClosedError


class _FakeTargetClosedError(Exception):
    pass


def test_is_browser_closed_error_by_message() -> None:
    exc = _FakeTargetClosedError(
        "Page.wait_for_timeout: Target page, context or browser has been closed"
    )
    assert is_browser_closed_error(exc) is True


def test_is_browser_closed_error_negative() -> None:
    assert is_browser_closed_error(TimeoutError("timeout")) is False


def test_browser_closed_error_is_run_error() -> None:
    assert issubclass(BrowserClosedError, Exception)
