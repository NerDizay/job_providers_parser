"""PostgreSQL: подключение и работа с таблицами"""

import json
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import asyncpg

from parser.errors import RunError
from parser.search import SearchConfig, build_search_config
from parser.vacancy_action import RequiredAction
from parser.vacancy_status import EmployerResponseStatus
from parser.settings import (
    HEADHUNTER_JOB_PROVIDER_NAME,
    POSTGRES_DATABASE,
    POSTGRES_HOST,
    POSTGRES_PASSWORD,
    POSTGRES_PORT,
    POSTGRES_USER,
)
from parser.dto import Vacancy

SEARCH_CONFIG_SOURCE_SEARCH = "search"
SEARCH_CONFIG_SOURCE_RECOMMENDATIONS = "recommendations"


class Database:
    """Асинхронный доступ к PostgreSQL."""

    def __init__(
        self,
        host: str,
        port: int,
        database: str,
        user: str,
        password: str,
    ) -> None:
        self.host = host
        self.port = port
        self.database = database
        self.user = user
        self.password = password
        self.pool: Optional[asyncpg.Pool] = None
        self._headhunter_provider_id: Optional[int] = None

    @classmethod
    def create(cls) -> "Database":
        return cls(
            host=POSTGRES_HOST,
            port=POSTGRES_PORT,
            database=POSTGRES_DATABASE,
            user=POSTGRES_USER,
            password=POSTGRES_PASSWORD,
        )

    async def connect(self) -> None:
        self.pool = await asyncpg.create_pool(
            host=self.host,
            port=self.port,
            database=self.database,
            user=self.user,
            password=self.password,
            min_size=1,
            max_size=5,
        )

    async def close(self) -> None:
        if self.pool:
            await self.pool.close()
            self.pool = None

    def _require_pool(self) -> asyncpg.Pool:
        if self.pool is None:
            raise RuntimeError("PostgreSQL pool is not connected")
        return self.pool

    async def vacancy_exists(self, vacancy_id: str) -> bool:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            value = await conn.fetchval(
                "SELECT 1 FROM vacancies WHERE id = $1",
                vacancy_id,
            )
            return value is not None

    async def save_vacancy(self, vacancy: Vacancy) -> None:
        pool = self._require_pool()
        company_blacklisted = await self.is_company_blacklisted(vacancy.company)
        job_provider_id = await self.get_headhunter_provider_id()
        async with pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO vacancies (
                    id, title, company, description, url, salary,
                    responded, responded_at, blacklisted, employer_response,
                    job_provider_id, dead, required_action
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, FALSE, $12)
                ON CONFLICT (id) DO UPDATE SET
                    title = EXCLUDED.title,
                    company = EXCLUDED.company,
                    description = EXCLUDED.description,
                    url = EXCLUDED.url,
                    salary = EXCLUDED.salary,
                    blacklisted = vacancies.blacklisted OR EXCLUDED.blacklisted
                """,
                vacancy.id,
                vacancy.title,
                vacancy.company,
                vacancy.description,
                vacancy.url,
                vacancy.salary,
                vacancy.responded,
                vacancy.responded_at,
                company_blacklisted,
                EmployerResponseStatus.UNKNOWN,
                job_provider_id,
                RequiredAction.NONE,
            )

    async def get_job_provider_id(self, name: str) -> int:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            provider_id = await conn.fetchval(
                "SELECT id FROM job_providers WHERE name = $1",
                name,
            )
        if provider_id is None:
            raise RunError(f"Job-провайдер не найден: {name}")
        return int(provider_id)

    async def get_headhunter_provider_id(self) -> int:
        if self._headhunter_provider_id is None:
            self._headhunter_provider_id = await self.get_job_provider_id(
                HEADHUNTER_JOB_PROVIDER_NAME
            )
        return self._headhunter_provider_id

    async def is_company_blacklisted(self, company_name: str) -> bool:
        normalized = company_name.strip().lower()
        if not normalized:
            return False
        pool = self._require_pool()
        async with pool.acquire() as conn:
            value = await conn.fetchval(
                """
                SELECT 1 FROM blacklisted_companies
                WHERE lower(trim(name)) = $1
                LIMIT 1
                """,
                normalized,
            )
        return value is not None

    async def link_vacancy_search_config(
        self, vacancy_id: str, search_config_id: int
    ) -> None:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO vacancies_search_configs (vacancy_id, searchconfig_id)
                VALUES ($1, $2)
                ON CONFLICT DO NOTHING
                """,
                vacancy_id,
                search_config_id,
            )

    async def get_active_search_config_id(self) -> int:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            config_id = await conn.fetchval(
                """
                SELECT id FROM search_config
                WHERE is_active = TRUE
                  AND source = $1
                ORDER BY id
                LIMIT 1
                """,
                SEARCH_CONFIG_SOURCE_SEARCH,
            )
        if config_id is None:
            raise RunError(
                "Активные настройки поиска не найдены — выберите их в admin/"
            )
        return int(config_id)

    async def get_recommendations_search_config_id(self) -> int:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            config_id = await conn.fetchval(
                """
                SELECT id FROM search_config
                WHERE source = $1
                ORDER BY id
                LIMIT 1
                """,
                SEARCH_CONFIG_SOURCE_RECOMMENDATIONS,
            )
        if config_id is None:
            raise RunError(
                "Настройка подборки под резюме не найдена — выполните migrate в admin/"
            )
        return int(config_id)

    async def get_search_config_id_for_collection(self, collection_mode: str) -> int:
        if collection_mode == SEARCH_CONFIG_SOURCE_RECOMMENDATIONS:
            return await self.get_recommendations_search_config_id()
        return await self.get_active_search_config_id()

    async def get_cover_letter_for_vacancies(self, vacancy_ids: list[str]) -> str:
        if not vacancy_ids:
            return (await self.get_search_config()).cover_letter

        pool = self._require_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT DISTINCT sc.cover_letter
                FROM vacancies_search_configs vsc
                JOIN search_config sc ON sc.id = vsc.searchconfig_id
                WHERE vsc.vacancy_id = ANY($1::text[])
                """,
                vacancy_ids,
            )
        if len(rows) == 1:
            return rows[0]["cover_letter"]
        return (await self.get_search_config()).cover_letter

    async def get_vacancy(self, vacancy_id: str) -> Optional[Vacancy]:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT id, title, company, description, url, salary,
                       responded, responded_at
                FROM vacancies WHERE id = $1
                """,
                vacancy_id,
            )
        if row is None:
            return None
        return Vacancy(
            id=row["id"],
            title=row["title"],
            company=row["company"],
            description=row["description"],
            url=row["url"],
            salary=row["salary"],
            responded=row["responded"],
            responded_at=(
                row["responded_at"].isoformat() if row["responded_at"] else None
            ),
        )

    async def mark_vacancy_responded(
        self, vacancy_id: str, status: str = "responded"
    ) -> None:
        pool = self._require_pool()
        now = datetime.now(timezone.utc)
        async with pool.acquire() as conn:
            await conn.execute(
                """
                UPDATE vacancies
                SET responded = $2, responded_at = $3
                WHERE id = $1
                """,
                vacancy_id,
                status,
                now,
            )

    async def get_vacancy_employer_response(self, vacancy_id: str) -> int:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            value = await conn.fetchval(
                "SELECT employer_response FROM vacancies WHERE id = $1",
                vacancy_id,
            )
        if value is None:
            return 0
        return int(value)

    async def update_vacancy_employer_response(
        self, vacancy_id: str, employer_response: int
    ) -> None:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                """
                UPDATE vacancies
                SET employer_response = $2
                WHERE id = $1
                """,
                vacancy_id,
                employer_response,
            )

    async def get_vacancy_employer_responses(
        self, vacancy_ids: list[str]
    ) -> dict[str, int]:
        if not vacancy_ids:
            return {}
        pool = self._require_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT id, employer_response
                FROM vacancies
                WHERE id = ANY($1::text[])
                """,
                vacancy_ids,
            )
        return {row["id"]: int(row["employer_response"]) for row in rows}

    async def apply_status_check_chunk(
        self,
        *,
        response_updates: dict[str, int],
        dead_ids: list[str],
        checked_ids: list[str],
    ) -> None:
        if not response_updates and not dead_ids and not checked_ids:
            return
        pool = self._require_pool()
        async with pool.acquire() as conn:
            async with conn.transaction():
                for vacancy_id, employer_response in response_updates.items():
                    await conn.execute(
                        """
                        UPDATE vacancies
                        SET employer_response = $2
                        WHERE id = $1
                        """,
                        vacancy_id,
                        employer_response,
                    )
                if dead_ids:
                    await conn.execute(
                        """
                        UPDATE vacancies
                        SET dead = TRUE
                        WHERE id = ANY($1::text[])
                        """,
                        dead_ids,
                    )
                if checked_ids:
                    await conn.execute(
                        """
                        UPDATE vacancies
                        SET status_checked_at = NOW()
                        WHERE id = ANY($1::text[])
                        """,
                        checked_ids,
                    )

    async def partition_vacancy_ids_by_recent_status_check(
        self,
        vacancy_ids: list[str],
        *,
        cooldown_hours: int,
    ) -> tuple[list[str], list[str]]:
        if not vacancy_ids:
            return [], []
        pool = self._require_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT id, status_checked_at
                FROM vacancies
                WHERE id = ANY($1::text[])
                """,
                vacancy_ids,
            )
        checked_map = {row["id"]: row["status_checked_at"] for row in rows}
        ready_ids: list[str] = []
        recent_ids: list[str] = []
        cutoff = datetime.now(timezone.utc) - timedelta(hours=cooldown_hours)
        for vacancy_id in vacancy_ids:
            checked_at = checked_map.get(vacancy_id)
            if checked_at is not None and checked_at > cutoff:
                recent_ids.append(vacancy_id)
            else:
                ready_ids.append(vacancy_id)
        return ready_ids, recent_ids

    async def blacklist_vacancies_for_company(self, company_name: str) -> int:
        normalized = company_name.strip().lower()
        if not normalized:
            return 0
        pool = self._require_pool()
        async with pool.acquire() as conn:
            result = await conn.execute(
                """
                UPDATE vacancies
                SET blacklisted = TRUE
                WHERE lower(trim(company)) = $1
                  AND blacklisted = FALSE
                """,
                normalized,
            )
        return int(result.split()[-1])

    async def partition_vacancy_ids_by_dead(
        self, vacancy_ids: list[str]
    ) -> tuple[list[str], list[str]]:
        if not vacancy_ids:
            return [], []
        pool = self._require_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT id, dead
                FROM vacancies
                WHERE id = ANY($1::text[])
                """,
                vacancy_ids,
            )
        dead_ids = {row["id"] for row in rows if row["dead"]}
        active_ids = [vacancy_id for vacancy_id in vacancy_ids if vacancy_id not in dead_ids]
        return active_ids, [vacancy_id for vacancy_id in vacancy_ids if vacancy_id in dead_ids]

    async def mark_vacancy_required_action(
        self, vacancy_id: str, required_action: int
    ) -> None:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                """
                UPDATE vacancies
                SET required_action = $2
                WHERE id = $1
                """,
                vacancy_id,
                required_action,
            )

    async def mark_vacancy_dead(self, vacancy_id: str) -> None:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                """
                UPDATE vacancies
                SET dead = TRUE
                WHERE id = $1
                """,
                vacancy_id,
            )

    async def save_collection_stats(self, stats: dict[str, Any]) -> None:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                """
                UPDATE collection_stats
                SET total_found = $1,
                    collected = $2,
                    pages_parsed = $3,
                    updated_at = NOW()
                WHERE id = 1
                """,
                stats.get("total_found", 0),
                stats.get("collected", 0),
                stats.get("pages_parsed", 0),
            )

    async def get_cookies(self) -> Optional[str]:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow("SELECT value FROM cookies WHERE id = 1")
        if row is None or row["value"] is None:
            return None
        value = row["value"]
        if isinstance(value, str):
            return value
        return json.dumps(value, ensure_ascii=False)

    async def set_cookies(self, value: str) -> None:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                "UPDATE cookies SET value = $1::jsonb WHERE id = 1",
                value,
            )

    async def get_search_config(self) -> SearchConfig:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT text, excluded_text, salary, experience, search_fields, cover_letter
                FROM search_config
                WHERE is_active = TRUE
                  AND source = $1
                ORDER BY id
                LIMIT 1
                """,
                SEARCH_CONFIG_SOURCE_SEARCH,
            )
        if row is None:
            raise RunError(
                "Настройки поиска не найдены — выполните migrate в admin/"
            )
        return build_search_config(
            text=row["text"],
            excluded_text=row["excluded_text"],
            salary=row["salary"],
            experience=row["experience"],
            search_fields=row["search_fields"],
            cover_letter=row["cover_letter"],
        )
