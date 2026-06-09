"""Результат проверки статуса откликов на hh.ru."""

from dataclasses import dataclass, field


@dataclass
class VacancyStatusUpdate:
    vacancy_id: str
    status: int
    last_state: str | None
    previous_status: int


@dataclass
class StatusCheckResult:
    checked: int = 0
    updated: int = 0
    invited: int = 0
    rejected: int = 0
    unchanged: int = 0
    failed: int = 0
    dead: int = 0
    skipped_dead: int = 0
    skipped_recent: int = 0
    aborted: bool = False
    abort_message: str = ""
    captcha_resolved: bool = False
    captcha_resolve_count: int = 0
    updates: list[VacancyStatusUpdate] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
