"""Тесты флага dead для недоступных вакансий."""

import asyncio
from unittest.mock import AsyncMock, patch

from parser.errors import VacancyUnavailableError
from parser.services.vacancy_status_check import check_vacancy_statuses


def test_check_vacancy_statuses_marks_dead_on_403() -> None:
    async def run() -> None:
        db = AsyncMock()
        db.partition_vacancy_ids_by_dead.return_value = (["133905649"], [])
        db.partition_vacancy_ids_by_recent_status_check.return_value = (["133905649"], [])
        db.get_vacancy_employer_responses.return_value = {"133905649": 0}

        client = AsyncMock()
        client.fetch_vacancy_page.side_effect = VacancyUnavailableError(
            "Вакансия 133905649 недоступна: HTTP 403"
        )
        client.__aenter__ = AsyncMock(return_value=client)
        client.__aexit__ = AsyncMock(return_value=False)

        with (
            patch(
                "parser.services.vacancy_status_check.load_cookies_from_db",
                AsyncMock(return_value=[]),
            ),
            patch(
                "parser.services.vacancy_status_check.resolve_hh_base_url",
                return_value="https://hh.ru",
            ),
            patch(
                "parser.services.vacancy_status_check.HhApplicantClient",
                return_value=client,
            ),
        ):
            result = await check_vacancy_statuses(["133905649"], db=db, delay_seconds=0)

        db.apply_status_check_chunk.assert_awaited_once_with(
            response_updates={},
            dead_ids=["133905649"],
            checked_ids=["133905649"],
        )
        assert result.dead == 1
        assert result.failed == 0

    asyncio.run(run())


def test_check_vacancy_statuses_skips_already_dead() -> None:
    async def run() -> None:
        db = AsyncMock()
        db.partition_vacancy_ids_by_dead.return_value = ([], ["133905649"])

        with (
            patch(
                "parser.services.vacancy_status_check.load_cookies_from_db",
                AsyncMock(return_value=[]),
            ),
            patch(
                "parser.services.vacancy_status_check.resolve_hh_base_url",
                return_value="https://hh.ru",
            ),
            patch("parser.services.vacancy_status_check.HhApplicantClient") as client_cls,
        ):
            result = await check_vacancy_statuses(["133905649"], db=db, delay_seconds=0)

        assert result.skipped_dead == 1
        assert result.checked == 0
        client_cls.assert_not_called()

    asyncio.run(run())
