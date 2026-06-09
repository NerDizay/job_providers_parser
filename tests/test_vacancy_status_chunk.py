"""Тесты чанковой проверки статусов."""

import asyncio
from unittest.mock import AsyncMock, patch

from parser.errors import CaptchaRedirectError
from parser.services.vacancy_status_check import check_vacancy_statuses

HTML_OK = (
    '"negotiations":{"topicList":[{"id":1,'
    '"vacancyId":{vid},"lastState":"INTERVIEW","initialState":"RESPONSE"}]}}'
)


def test_captcha_in_chunk_saves_successful_results_first() -> None:
    async def run() -> None:
        db = AsyncMock()
        db.partition_vacancy_ids_by_dead.return_value = (["1", "2"], [])
        db.partition_vacancy_ids_by_recent_status_check.return_value = (["1", "2"], [])
        db.get_vacancy_employer_responses.return_value = {"1": 0, "2": 0}

        client = AsyncMock()

        async def fetch(vacancy_id: str) -> str:
            if vacancy_id == "2":
                raise CaptchaRedirectError("https://hh.ru/account/captcha?backurl=/vacancy/2")
            return HTML_OK.replace("{vid}", vacancy_id)

        client.fetch_vacancy_page.side_effect = fetch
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
            patch(
                "parser.services.vacancy_status_check.resolve_captcha_via_browser",
                AsyncMock(return_value=False),
            ),
        ):
            result = await check_vacancy_statuses(["1", "2"], db=db, delay_seconds=0)

        db.apply_status_check_chunk.assert_awaited_once_with(
            response_updates={"1": 1},
            dead_ids=[],
            checked_ids=["1"],
        )
        assert result.updated == 1
        assert result.aborted is True
        assert result.abort_message == "Капча не решена"

    asyncio.run(run())


def test_captcha_resolve_resumes_remaining_vacancies() -> None:
    async def run() -> None:
        db = AsyncMock()
        db.partition_vacancy_ids_by_dead.return_value = (["1", "2"], [])
        db.partition_vacancy_ids_by_recent_status_check.return_value = (["1", "2"], [])
        db.get_vacancy_employer_responses.return_value = {"1": 0, "2": 0}

        client = AsyncMock()
        calls: list[str] = []

        async def fetch(vacancy_id: str) -> str:
            calls.append(vacancy_id)
            if vacancy_id == "2" and calls.count("2") == 1:
                raise CaptchaRedirectError("https://hh.ru/account/captcha?backurl=/vacancy/2")
            return HTML_OK.replace("{vid}", vacancy_id)

        client.fetch_vacancy_page.side_effect = fetch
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
            patch(
                "parser.services.vacancy_status_check.resolve_captcha_via_browser",
                AsyncMock(return_value=True),
            ) as resolve_mock,
        ):
            result = await check_vacancy_statuses(["1", "2"], db=db, delay_seconds=0)

        assert resolve_mock.await_count == 1
        assert result.updated == 2
        assert result.aborted is False
        assert result.captcha_resolved is True
        assert result.captcha_resolve_count == 1
        assert calls == ["1", "2", "2"]

    asyncio.run(run())


def test_multiple_captcha_resolves_do_not_abort() -> None:
    async def run() -> None:
        db = AsyncMock()
        db.partition_vacancy_ids_by_dead.return_value = (["1", "2", "3", "4"], [])
        db.partition_vacancy_ids_by_recent_status_check.return_value = (["1", "2", "3", "4"], [])
        db.get_vacancy_employer_responses.return_value = {
            "1": 0,
            "2": 0,
            "3": 0,
            "4": 0,
        }

        client = AsyncMock()
        captcha_hits = {"2": 0, "4": 0}

        async def fetch(vacancy_id: str) -> str:
            if vacancy_id in captcha_hits:
                captcha_hits[vacancy_id] += 1
                if captcha_hits[vacancy_id] == 1:
                    raise CaptchaRedirectError(
                        f"https://hh.ru/account/captcha?backurl=/vacancy/{vacancy_id}"
                    )
            return HTML_OK.replace("{vid}", vacancy_id)

        client.fetch_vacancy_page.side_effect = fetch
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
            patch(
                "parser.services.vacancy_status_check.resolve_captcha_via_browser",
                AsyncMock(return_value=True),
            ) as resolve_mock,
        ):
            result = await check_vacancy_statuses(
                ["1", "2", "3", "4"],
                db=db,
                delay_seconds=0,
                chunk_size=2,
            )

        assert resolve_mock.await_count == 2
        assert result.aborted is False
        assert result.captcha_resolve_count == 2
        assert result.updated == 4

    asyncio.run(run())
