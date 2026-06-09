"""Утилиты дампа и восстановления PostgreSQL."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from django.conf import settings
from django.db import connection


def database_config() -> dict[str, str]:
    db = settings.DATABASES["default"]
    return {
        "host": db.get("HOST") or "localhost",
        "port": str(db.get("PORT") or 5432),
        "name": db["NAME"],
        "user": db["USER"],
        "password": db.get("PASSWORD") or "",
    }


def pg_env(password: str) -> dict[str, str]:
    env = os.environ.copy()
    env["PGPASSWORD"] = password
    return env


def database_has_data() -> bool:
    from hhdata.models import (
        BlacklistedCompany,
        Company,
        Cookies,
        JobProvider,
        SearchConfig,
        Vacancy,
    )

    models = (
        Vacancy,
        Cookies,
        SearchConfig,
        JobProvider,
        Company,
        BlacklistedCompany,
    )
    return any(model.objects.exists() for model in models)


def run_pg_dump(output_path: Path) -> None:
    config = database_config()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        "pg_dump",
        "--format=custom",
        "--no-owner",
        "--no-acl",
        "--file",
        str(output_path),
        "--host",
        config["host"],
        "--port",
        config["port"],
        "--username",
        config["user"],
        config["name"],
    ]
    subprocess.run(
        command,
        check=True,
        env=pg_env(config["password"]),
        capture_output=True,
        text=True,
    )


def run_pg_restore(dump_path: Path) -> None:
    config = database_config()
    command = [
        "pg_restore",
        "--clean",
        "--if-exists",
        "--no-owner",
        "--no-acl",
        "--host",
        config["host"],
        "--port",
        config["port"],
        "--username",
        config["user"],
        "--dbname",
        config["name"],
        str(dump_path),
    ]
    result = subprocess.run(
        command,
        env=pg_env(config["password"]),
        capture_output=True,
        text=True,
    )
    if result.returncode not in (0, 1):
        raise subprocess.CalledProcessError(
            result.returncode,
            command,
            output=result.stdout,
            stderr=result.stderr,
        )
