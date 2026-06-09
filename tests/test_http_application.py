"""Тесты HTTP-откликов."""

import asyncio
from unittest.mock import AsyncMock, patch

from parser.hh_client import ApplyResponse, PopupInfo
from parser.services.application_result import ApplicationResult
from parser.services.http_application import apply_to_vacancies_http
from parser.vacancy_action import NEGOTIATIONS_LIMIT_EXCEEDED, RequiredAction


def test_apply_stops_on_negotiations_limit_exceeded() -> None:
    async def run() -> None:
        db = AsyncMock()
        client = AsyncMock()
        client.register_interaction = AsyncMock()
        client.fetch_popup = AsyncMock(
            return_value=PopupInfo(
                resume_hash="hash",
                vacancy_id="1",
                letter_required=False,
                response_allowed=True,
            )
        )
        client.submit_response = AsyncMock(
            side_effect=[
                ApplyResponse(
                    success=False,
                    raw={"error": NEGOTIATIONS_LIMIT_EXCEEDED},
                ),
                ApplyResponse(success=True, raw={}),
            ]
        )
        client.__aenter__ = AsyncMock(return_value=client)
        client.__aexit__ = AsyncMock(return_value=False)

        with (
            patch(
                "parser.services.http_application.load_cookies_from_db",
                AsyncMock(return_value=[]),
            ),
            patch(
                "parser.services.http_application.resolve_hh_base_url",
                return_value="https://hh.ru",
            ),
            patch(
                "parser.services.http_application.HhApplicantClient",
                return_value=client,
            ),
        ):
            result = await apply_to_vacancies_http(
                ["1", "2"],
                db=db,
                cover_letter="letter",
                delay_seconds=0,
            )

        assert result.limit_reached is True
        assert result.failed == 1
        assert result.ok == 0
        assert client.submit_response.await_count == 1

    asyncio.run(run())


def test_apply_marks_questions_page() -> None:
    async def run() -> None:
        db = AsyncMock()
        client = AsyncMock()
        client.register_interaction = AsyncMock()
        client.fetch_popup = AsyncMock(return_value=None)
        client.__aenter__ = AsyncMock(return_value=client)
        client.__aexit__ = AsyncMock(return_value=False)

        with (
            patch(
                "parser.services.http_application.load_cookies_from_db",
                AsyncMock(return_value=[]),
            ),
            patch(
                "parser.services.http_application.resolve_hh_base_url",
                return_value="https://hh.ru",
            ),
            patch(
                "parser.services.http_application.HhApplicantClient",
                return_value=client,
            ),
        ):
            result = await apply_to_vacancies_http(
                ["123"],
                db=db,
                cover_letter="letter",
                delay_seconds=0,
            )

        db.mark_vacancy_required_action.assert_awaited_once_with(
            "123", RequiredAction.QUESTIONS_PAGE
        )
        assert result.skipped == 1

    asyncio.run(run())
