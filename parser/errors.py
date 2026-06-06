"""Кастомные исключения"""


class RunError(Exception):
    """Остановка прогона: ошибка шага сценария."""


class BrowserClosedError(RunError):
    """Браузер или вкладка закрыты пользователем."""


class NavigationError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(f"NavigationError: {message}")


class BrowserError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(f"BrowserError: {message}")
