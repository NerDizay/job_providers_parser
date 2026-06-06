"""Итоговый отчёт прогона: logs/last_run.json"""

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from parser.steps.context import RunContext


def write_last_run(
    path: Path,
    *,
    started_at: datetime,
    finished_at: datetime,
    status: str,
    log_file: Optional[Path],
    ctx: Optional[RunContext],
    fatal_error: Optional[str] = None,
) -> None:
    data: dict[str, Any] = {
        "started_at": started_at.isoformat(),
        "finished_at": finished_at.isoformat(),
        "status": status,
        "log_file": str(log_file) if log_file else None,
    }
    if fatal_error:
        data["fatal_error"] = fatal_error
    if ctx is not None:
        data.update(
            {
                "vacancies_count": ctx.vacancies_count,
                "collected_count": ctx.collected_count,
                "new_count": ctx.new_count,
                "applications_total": ctx.applications_total,
                "applications_ok": ctx.applications_ok,
                "applications_failed": ctx.applications_failed,
                "applications_skipped": ctx.applications_skipped,
                "do_clicks": ctx.options.do_clicks,
                "errors": ctx.run_errors,
            }
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
