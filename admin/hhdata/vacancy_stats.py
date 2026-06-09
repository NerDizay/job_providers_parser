"""Агрегированная статистика по таблице вакансий."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode

from django.db.models import Count, Q
from django.urls import reverse
from django.utils.html import format_html
from django.utils.safestring import SafeString, mark_safe

from .filters import (
    BLACKLIST_FILTER_ALL,
    BLACKLIST_FILTER_EXCLUDE,
    BLACKLIST_FILTER_ONLY,
    DEAD_FILTER_ALL,
    DEAD_FILTER_EXCLUDE,
    DEAD_FILTER_ONLY,
    EMPLOYER_RESPONSE_NO_REJECTION,
    default_vacancy_list_filters,
)
from .models import EmployerResponse, SearchConfig, Vacancy

VACANCY_CHANGE_LIST_URL = "admin:hhdata_vacancy_changelist"

CLEAN_Q = Q(dead=False, blacklisted=False)
CLEAN_NO_RESPONSE_Q = CLEAN_Q & ~Q(responded="responded")
CLEAN_NO_REJECTION_Q = CLEAN_Q & Q(
    employer_response__in=(
        EmployerResponse.INVITED,
        EmployerResponse.UNKNOWN,
    )
)


@dataclass(frozen=True)
class VacancyStatsRow:
    label: str
    total: int
    responded: int
    invited: int
    rejected: int
    blacklisted: int
    clean: int
    clean_no_response: int
    clean_no_rejection: int
    search_config_id: int | None = None


def _aggregate_stats(queryset) -> dict[str, int]:
    stats = queryset.aggregate(
        total=Count("id"),
        responded_count=Count("id", filter=Q(responded="responded")),
        invited=Count("id", filter=Q(employer_response=EmployerResponse.INVITED)),
        rejected=Count("id", filter=Q(employer_response=EmployerResponse.REJECTED)),
        blacklisted_count=Count("id", filter=Q(blacklisted=True)),
        clean=Count("id", filter=CLEAN_Q),
        clean_no_response=Count("id", filter=CLEAN_NO_RESPONSE_Q),
        clean_no_rejection=Count("id", filter=CLEAN_NO_REJECTION_Q),
    )
    return {
        "total": stats["total"] or 0,
        "responded": stats["responded_count"] or 0,
        "invited": stats["invited"] or 0,
        "rejected": stats["rejected"] or 0,
        "blacklisted": stats["blacklisted_count"] or 0,
        "clean": stats["clean"] or 0,
        "clean_no_response": stats["clean_no_response"] or 0,
        "clean_no_rejection": stats["clean_no_rejection"] or 0,
    }


def get_vacancy_statistics() -> dict[str, int]:
    return _aggregate_stats(Vacancy.objects.all())


def get_vacancy_statistics_by_search_config() -> list[VacancyStatsRow]:
    rows: list[VacancyStatsRow] = []
    for config in SearchConfig.objects.order_by("id"):
        stats = _aggregate_stats(Vacancy.objects.filter(search_configs=config))
        rows.append(
            VacancyStatsRow(
                label=config.display_name,
                search_config_id=config.pk,
                **stats,
            )
        )
    return rows


def get_vacancy_statistics_total_row() -> VacancyStatsRow:
    stats = get_vacancy_statistics()
    return VacancyStatsRow(label="Итого", **stats)


def build_vacancy_changelist_url(**filters: Any) -> str:
    params = {key: str(value) for key, value in filters.items() if value is not None}
    base_url = reverse(VACANCY_CHANGE_LIST_URL)
    if not params:
        return base_url
    return f"{base_url}?{urlencode(params)}"


def stat_count_link(count: int, **filters: Any) -> str | SafeString:
    if count == 0:
        return mark_safe('<span class="collection-stats-zero">0</span>')
    return format_html(
        '<a href="{}">{}</a>',
        build_vacancy_changelist_url(**filters),
        count,
    )


def _list_filters(**extra: Any) -> dict[str, Any]:
    return {**default_vacancy_list_filters(), **extra}


def build_collection_stats_table() -> list[dict[str, Any]]:
    table_rows: list[dict[str, Any]] = []

    for row in get_vacancy_statistics_by_search_config():
        assert row.search_config_id is not None
        config_filter = {"search_config": row.search_config_id}
        all_filter = {
            **config_filter,
            "dead": DEAD_FILTER_ALL,
            "blacklist": BLACKLIST_FILTER_ALL,
        }
        table_rows.append(
            {
                "label": row.label,
                "is_total": False,
                "total": stat_count_link(row.total, **all_filter),
                "responded": stat_count_link(
                    row.responded,
                    **all_filter,
                    has_responded="yes",
                ),
                "invited": stat_count_link(
                    row.invited,
                    **all_filter,
                    employer_response=EmployerResponse.INVITED,
                ),
                "rejected": stat_count_link(
                    row.rejected,
                    **all_filter,
                    employer_response=EmployerResponse.REJECTED,
                ),
                "blacklisted": stat_count_link(
                    row.blacklisted,
                    **config_filter,
                    dead=DEAD_FILTER_ALL,
                    blacklist=BLACKLIST_FILTER_ONLY,
                ),
                "clean": stat_count_link(row.clean, **_list_filters(**config_filter)),
                "clean_no_response": stat_count_link(
                    row.clean_no_response,
                    **_list_filters(**config_filter, has_responded="no"),
                ),
                "clean_no_rejection": stat_count_link(
                    row.clean_no_rejection,
                    **_list_filters(
                        **config_filter,
                        employer_response=EMPLOYER_RESPONSE_NO_REJECTION,
                    ),
                ),
            }
        )

    total = get_vacancy_statistics_total_row()
    table_rows.append(
        {
            "label": total.label,
            "is_total": True,
            "total": stat_count_link(
                total.total,
                dead=DEAD_FILTER_ALL,
                blacklist=BLACKLIST_FILTER_ALL,
            ),
            "responded": stat_count_link(
                total.responded,
                dead=DEAD_FILTER_ALL,
                blacklist=BLACKLIST_FILTER_ALL,
                has_responded="yes",
            ),
            "invited": stat_count_link(
                total.invited,
                dead=DEAD_FILTER_ALL,
                blacklist=BLACKLIST_FILTER_ALL,
                employer_response=EmployerResponse.INVITED,
            ),
            "rejected": stat_count_link(
                total.rejected,
                dead=DEAD_FILTER_ALL,
                blacklist=BLACKLIST_FILTER_ALL,
                employer_response=EmployerResponse.REJECTED,
            ),
            "blacklisted": stat_count_link(
                total.blacklisted,
                dead=DEAD_FILTER_ALL,
                blacklist=BLACKLIST_FILTER_ONLY,
            ),
            "clean": stat_count_link(total.clean, **_list_filters()),
            "clean_no_response": stat_count_link(
                total.clean_no_response,
                **_list_filters(has_responded="no"),
            ),
            "clean_no_rejection": stat_count_link(
                total.clean_no_rejection,
                **_list_filters(employer_response=EMPLOYER_RESPONSE_NO_REJECTION),
            ),
        }
    )
    return table_rows
