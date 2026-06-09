"""Тесты статистики вакансий для админки."""

import os
import sys

import django
from django.test import TestCase

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "admin"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "admin_site.settings")
django.setup()

from hhdata.models import EmployerResponse, SearchConfig, Vacancy  # noqa: E402
from hhdata.filters import (  # noqa: E402
    BLACKLIST_FILTER_ALL,
    DEAD_FILTER_ALL,
    EMPLOYER_RESPONSE_NO_REJECTION,
)
from hhdata.vacancy_stats import (  # noqa: E402
    build_collection_stats_table,
    build_vacancy_changelist_url,
    get_vacancy_statistics_by_search_config,
    stat_count_link,
)


class VacancyStatsTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        cls.config_a = SearchConfig.objects.create(alias="Python")
        cls.config_b = SearchConfig.objects.create(alias="Go")

        cls.vacancy_a = Vacancy.objects.create(
            id="1001",
            title="Python dev",
            company="A",
            description="",
            responded="responded",
            employer_response=EmployerResponse.INVITED,
            job_provider_id=1,
        )
        cls.vacancy_a.search_configs.add(cls.config_a)

        cls.vacancy_b = Vacancy.objects.create(
            id="1002",
            title="Go dev",
            company="B",
            description="",
            responded="responded",
            employer_response=EmployerResponse.REJECTED,
            blacklisted=True,
            job_provider_id=1,
        )
        cls.vacancy_b.search_configs.add(cls.config_b)

        cls.vacancy_shared = Vacancy.objects.create(
            id="1003",
            title="Fullstack",
            company="C",
            description="",
            employer_response=EmployerResponse.UNKNOWN,
            job_provider_id=1,
        )
        cls.vacancy_shared.search_configs.add(cls.config_a, cls.config_b)

    def test_stats_by_search_config(self) -> None:
        rows = {row.search_config_id: row for row in get_vacancy_statistics_by_search_config()}

        config_a = rows[self.config_a.id]
        assert config_a.total == 2
        assert config_a.responded == 1
        assert config_a.invited == 1

        config_b = rows[self.config_b.id]
        assert config_b.total == 2
        assert config_b.rejected == 1
        assert config_b.blacklisted == 1
        assert config_b.clean == 1
        assert config_b.clean_no_rejection == 1

        config_a = rows[self.config_a.id]
        assert config_a.clean == 2
        assert config_a.clean_no_response == 1
        assert config_a.clean_no_rejection == 2

    def test_build_vacancy_changelist_url_with_filters(self) -> None:
        url = build_vacancy_changelist_url(
            search_config=self.config_a.id,
            has_responded="yes",
        )
        assert f"search_config={self.config_a.id}" in url
        assert "has_responded=yes" in url

    def test_stat_count_link_zero_has_no_anchor(self) -> None:
        link = stat_count_link(0, search_config=self.config_a.id)
        assert "href=" not in str(link)
        assert "collection-stats-zero" in str(link)

    def test_build_collection_stats_table_has_total_row(self) -> None:
        table = build_collection_stats_table()
        labels = [row["label"] for row in table]

        assert self.config_a.display_name in labels
        assert self.config_b.display_name in labels
        assert table[-1]["label"] == "Итого"
        assert table[-1]["is_total"] is True
        assert "href=" in str(table[-1]["total"])
        assert "clean" in table[0]
        assert "clean_no_response" in table[0]
        assert "has_responded=no" in str(table[0]["clean_no_response"])
        assert DEAD_FILTER_ALL in str(table[0]["total"])
        assert BLACKLIST_FILTER_ALL in str(table[0]["total"])
        assert "dead=no" in str(table[0]["clean"])
        assert "blacklist=no" in str(table[0]["clean"])
        assert EMPLOYER_RESPONSE_NO_REJECTION in str(table[0]["clean_no_rejection"])
