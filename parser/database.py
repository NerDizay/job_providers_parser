"""PostgreSQL: подключение и работа с таблицами"""

import json
from datetime import datetime, timezone
from typing import Any, Optional

import asyncpg

from parser.settings import (
    POSTGRES_DATABASE,
    POSTGRES_HOST,
    POSTGRES_PASSWORD,
    POSTGRES_PORT,
    POSTGRES_USER,
)
from parser.dto import Vacancy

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
        await self._ensure_schema()

    async def close(self) -> None:
        if self.pool:
            await self.pool.close()
            self.pool = None

    def _require_pool(self) -> asyncpg.Pool:
        if self.pool is None:
            raise RuntimeError("PostgreSQL pool is not connected")
        return self.pool

    async def _ensure_schema(self) -> None:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS vacancies (
                    id VARCHAR(32) PRIMARY KEY,
                    title TEXT NOT NULL,
                    company TEXT NOT NULL DEFAULT '',
                    description TEXT NOT NULL DEFAULT '',
                    url TEXT,
                    salary TEXT,
                    responded VARCHAR(32),
                    responded_at TIMESTAMPTZ,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
            """)
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS cookies (
                    id INTEGER PRIMARY KEY DEFAULT 1,
                    value JSONB NOT NULL DEFAULT '[]'::jsonb,
                    CONSTRAINT single_cookies_row CHECK (id = 1)
                )
            """)
            await conn.execute("""
                INSERT INTO cookies (id) VALUES (1)
                ON CONFLICT (id) DO NOTHING
            """)
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS collection_stats (
                    id INTEGER PRIMARY KEY DEFAULT 1,
                    total_found INTEGER NOT NULL DEFAULT 0,
                    collected INTEGER NOT NULL DEFAULT 0,
                    pages_parsed INTEGER NOT NULL DEFAULT 0,
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    CONSTRAINT single_stats_row CHECK (id = 1)
                )
            """)
            await conn.execute("""
                INSERT INTO collection_stats (id) VALUES (1)
                ON CONFLICT (id) DO NOTHING
            """)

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
        async with pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO vacancies (
                    id, title, company, description, url, salary,
                    responded, responded_at
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                ON CONFLICT (id) DO UPDATE SET
                    title = EXCLUDED.title,
                    company = EXCLUDED.company,
                    description = EXCLUDED.description,
                    url = EXCLUDED.url,
                    salary = EXCLUDED.salary,
                    responded = EXCLUDED.responded,
                    responded_at = EXCLUDED.responded_at
                """,
                vacancy.id,
                vacancy.title,
                vacancy.company,
                vacancy.description,
                vacancy.url,
                vacancy.salary,
                vacancy.responded,
                vacancy.responded_at,
            )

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
