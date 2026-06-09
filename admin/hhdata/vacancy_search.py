"""Поиск и исключение по названию вакансии в changelist admin."""

from __future__ import annotations

from django.db.models import Q, QuerySet

TITLE_EXCLUDE_PARAM = "title_exclude"


def parse_title_exclude_words(raw: str) -> list[str]:
    if not raw or not str(raw).strip():
        return []

    parts: list[str] = []
    seen: set[str] = set()
    for chunk in str(raw).replace(";", ",").split(","):
        word = chunk.strip()
        if not word:
            continue
        key = word.casefold()
        if key in seen:
            continue
        seen.add(key)
        parts.append(word)
    return parts


def apply_title_exclude(queryset: QuerySet, raw: str) -> QuerySet:
    words = parse_title_exclude_words(raw)
    if not words:
        return queryset

    condition = Q()
    for word in words:
        condition |= Q(title__icontains=word)
    return queryset.exclude(condition)
