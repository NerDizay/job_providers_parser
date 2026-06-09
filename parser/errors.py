"""Кастомные исключения"""


class RunError(Exception):
    """Остановка прогона: ошибка шага сценария."""


class BrowserClosedError(RunError):
    """Браузер или вкладка закрыты пользователем."""


class VacancyUnavailableError(RunError):
    """Вакансия не найдена или недоступна (HTTP 403/404)."""


class CaptchaRedirectError(RunError):
    """Редирект на страницу капчи — проверку нужно прервать."""

    def __init__(self, redirect_url: str) -> None:
        self.redirect_url = redirect_url
        super().__init__(f"Нужно пройти капчу: {redirect_url}")


class UnknownRedirectError(RunError):
    """Неожиданный редирект при HTTP-запросе."""

    def __init__(self, redirect_url: str) -> None:
        self.redirect_url = redirect_url
        super().__init__(f"Неизвестный редирект: {redirect_url}")


class NavigationError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(f"NavigationError: {message}")


class BrowserError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(f"BrowserError: {message}")
