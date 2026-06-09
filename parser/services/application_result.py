"""Результат пакетного отклика на вакансии."""

from dataclasses import dataclass, field


@dataclass
class ApplicationResult:
    ok: int = 0
    failed: int = 0
    skipped: int = 0
    cancelled: bool = False
    limit_reached: bool = False
    errors: list[str] = field(default_factory=list)
