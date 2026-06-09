"""Статус отклика на hh.ru: приглашение / отказ."""

from __future__ import annotations

import re


class EmployerResponseStatus:
    UNKNOWN = 0
    INVITED = 1
    REJECTED = 2


INVITED_NEGOTIATION_STATES = frozenset({"INTERVIEW", "INVITATION"})
REJECTED_NEGOTIATION_STATES = frozenset({"DISCARD"})


def map_negotiation_state(last_state: str | None) -> int:
    if not last_state:
        return EmployerResponseStatus.UNKNOWN
    if last_state in REJECTED_NEGOTIATION_STATES:
        return EmployerResponseStatus.REJECTED
    if last_state in INVITED_NEGOTIATION_STATES:
        return EmployerResponseStatus.INVITED
    return EmployerResponseStatus.UNKNOWN


def parse_negotiation_state_from_html(html: str, vacancy_id: str) -> str | None:
    """Извлекает lastState переговоров по вакансии из HTML страницы."""
    escaped_id = re.escape(vacancy_id)
    patterns = (
        rf'"vacancyId"\s*:\s*{escaped_id}[\s\S]{{0,1500}}?"lastState"\s*:\s*"(\w+)"',
        rf'"lastState"\s*:\s*"(\w+)"[\s\S]{{0,1500}}?"vacancyId"\s*:\s*{escaped_id}',
    )
    for pattern in patterns:
        match = re.search(pattern, html)
        if match:
            return match.group(1)
    return None


def parse_employer_response_from_html(html: str, vacancy_id: str) -> int:
    last_state = parse_negotiation_state_from_html(html, vacancy_id)
    return map_negotiation_state(last_state)
