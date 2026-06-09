"""Тесты обработки редиректов hh.ru."""

from unittest.mock import MagicMock

import pytest

from parser.errors import CaptchaRedirectError, UnknownRedirectError
from parser.hh_client import HhApplicantClient


def _response(url: str, *, history: list | None = None) -> MagicMock:
    response = MagicMock()
    response.url = url
    response.history = history or []
    return response


def test_captcha_redirect_aborts() -> None:
    request_url = "https://hh.ru/vacancy/1"
    response = _response(
        "https://hh.ru/account/captcha?backurl=/vacancy/1",
        history=[MagicMock()],
    )
    with pytest.raises(CaptchaRedirectError) as exc_info:
        HhApplicantClient._ensure_no_unexpected_redirect(request_url, response)
    assert "captcha" in exc_info.value.redirect_url


def test_unknown_redirect_aborts() -> None:
    request_url = "https://hh.ru/vacancy/1"
    response = _response(
        "https://hh.ru/some/other/page",
        history=[MagicMock()],
    )
    with pytest.raises(UnknownRedirectError) as exc_info:
        HhApplicantClient._ensure_no_unexpected_redirect(request_url, response)
    assert exc_info.value.redirect_url.endswith("/some/other/page")


def test_no_redirect_passes() -> None:
    request_url = "https://hh.ru/vacancy/1"
    response = _response("https://hh.ru/vacancy/1")
    HhApplicantClient._ensure_no_unexpected_redirect(request_url, response)
