"""Тесты ApplicationDialogs"""

import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest

from parser.browser.application import ApplicationDialogs, ApplicationScreen
from parser.browser.selectors import DialogSelectors, VacancyPageSelectors


def _make_locator(count: int) -> MagicMock:
    locator = MagicMock()
    locator.first = locator
    locator.count = AsyncMock(return_value=count)
    return locator


def _make_page(counts: dict[str, int]) -> MagicMock:
    page = MagicMock()

    def locator(selector: str) -> MagicMock:
        return _make_locator(counts.get(selector, 0))

    page.locator = locator
    return page


@pytest.fixture
def dialogs() -> ApplicationDialogs:
    humanizer = MagicMock()
    humanizer.wait = AsyncMock()
    return ApplicationDialogs(humanizer)


def test_detect_country_confirmation(dialogs: ApplicationDialogs) -> None:
    page = _make_page({DialogSelectors.COUNTRY_DIALOG_RELOCATION: 1})
    screen = asyncio.run(dialogs.detect_screen(page))
    assert screen == ApplicationScreen.COUNTRY_CONFIRMATION


def test_detect_cover_letter_dialog(dialogs: ApplicationDialogs) -> None:
    page = _make_page(
        {
            VacancyPageSelectors.COVER_LETTER_INPUT: 1,
            VacancyPageSelectors.SUBMIT_BUTTON: 1,
        }
    )
    screen = asyncio.run(dialogs.detect_screen(page))
    assert screen == ApplicationScreen.COVER_LETTER_DIALOG


def test_detect_questions_page(dialogs: ApplicationDialogs) -> None:
    page = _make_page({VacancyPageSelectors.QUESTION_LABELS: 1})
    screen = asyncio.run(dialogs.detect_screen(page))
    assert screen == ApplicationScreen.QUESTIONS_PAGE


def test_detect_cover_letter_page(dialogs: ApplicationDialogs) -> None:
    page = _make_page({VacancyPageSelectors.COVER_LETTER_INPUT: 1})
    screen = asyncio.run(dialogs.detect_screen(page))
    assert screen == ApplicationScreen.COVER_LETTER_PAGE


def test_detect_simple_response(dialogs: ApplicationDialogs) -> None:
    page = _make_page({})
    screen = asyncio.run(dialogs.detect_screen(page))
    assert screen == ApplicationScreen.SIMPLE_RESPONSE


def test_verify_simple_response_success_text(dialogs: ApplicationDialogs) -> None:
    page = _make_page({VacancyPageSelectors.RESPONSE_SUCCESS_INDICATORS[0]: 1})
    result = asyncio.run(dialogs.handle_screen(page, ApplicationScreen.SIMPLE_RESPONSE))
    assert result is True


def test_verify_simple_response_hidden_button(dialogs: ApplicationDialogs) -> None:
    page = _make_page({VacancyPageSelectors.RESPONSE_BUTTON: 0})
    result = asyncio.run(dialogs.handle_screen(page, ApplicationScreen.SIMPLE_RESPONSE))
    assert result is True


def test_verify_simple_response_still_apply_button(dialogs: ApplicationDialogs) -> None:
    page = _make_page({VacancyPageSelectors.RESPONSE_BUTTON: 1})
    result = asyncio.run(dialogs.handle_screen(page, ApplicationScreen.SIMPLE_RESPONSE))
    assert result is False


def test_questions_page_is_skippable() -> None:
    assert ApplicationScreen.QUESTIONS_PAGE.is_skippable is True
    assert ApplicationScreen.SIMPLE_RESPONSE.is_skippable is False
