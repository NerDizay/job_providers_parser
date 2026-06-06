"""Обработка ошибок Playwright."""

from parser.errors import BrowserClosedError

_BROWSER_CLOSED_MARKERS = (
    "Target page, context or browser has been closed",
    "Browser has been closed",
    "Target closed",
)


def is_browser_closed_error(exc: BaseException) -> bool:
    message = str(exc)
    return any(marker in message for marker in _BROWSER_CLOSED_MARKERS)


def raise_browser_closed(exc: BaseException) -> None:
    if is_browser_closed_error(exc):
        raise BrowserClosedError("Браузер закрыт пользователем") from exc
