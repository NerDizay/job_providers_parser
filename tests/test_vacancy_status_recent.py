"""Тесты пропуска недавно проверенных вакансий."""

import asyncio
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

from parser.database import Database
from parser.services.vacancy_status_check import check_vacancy_statuses


def test_partition_vacancy_ids_by_recent_status_check() -> None:
    async def run() -> None:
        db = Database.__new__(Database)

        now = datetime(2026, 6, 6, 12, 0, tzinfo=timezone.utc)
        recent_at = now - timedelta(hours=2)
        old_at = now - timedelta(hours=48)

        conn = AsyncMock()
        conn.fetch.return_value = [
            {"id": "recent", "status_checked_at": recent_at},
            {"id": "old", "status_checked_at": old_at},
            {"id": "never", "status_checked_at": None},
        ]
        pool = MagicMock()
        pool.acquire.return_value.__aenter__ = AsyncMock(return_value=conn)
        pool.acquire.return_value.__aexit__ = AsyncMock(return_value=False)
        db.pool = pool

        with patch("parser.database.datetime") as dt_mock:
            dt_mock.now.return_value = now
            ready, recent = await db.partition_vacancy_ids_by_recent_status_check(
                ["recent", "old", "never"],
                cooldown_hours=24,
            )

        assert ready == ["old", "never"]
        assert recent == ["recent"]

    asyncio.run(run())


def test_check_vacancy_statuses_skips_recently_checked() -> None:
    async def run() -> None:
        db = AsyncMock()
        db.partition_vacancy_ids_by_dead.return_value = (["1", "2"], [])
        db.partition_vacancy_ids_by_recent_status_check.return_value = ([], ["1", "2"])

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
            result = await check_vacancy_statuses(["1", "2"], db=db, delay_seconds=0)

        assert result.skipped_recent == 2
        assert result.checked == 0
        client_cls.assert_not_called()

    asyncio.run(run())
