"""Тесты исключения по названию вакансии в admin."""

import os
import sys

import django
from django.contrib import admin
from django.test import RequestFactory, TestCase

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "admin"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "admin_site.settings")
django.setup()

from hhdata.admin import VacancyAdmin  # noqa: E402
from hhdata.filters import (  # noqa: E402
    BLACKLIST_FILTER_EXCLUDE,
    DEAD_FILTER_EXCLUDE,
)
from hhdata.models import SearchConfig, Vacancy  # noqa: E402
from hhdata.vacancy_search import (  # noqa: E402
    apply_title_exclude,
    parse_title_exclude_words,
)


class VacancyTitleExcludeTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        cls.vacancy_python = Vacancy.objects.create(
            id="exclude-test-python",
            title="Python Developer",
            company="A",
            description="",
            job_provider_id=1,
        )
        cls.vacancy_java = Vacancy.objects.create(
            id="exclude-test-java",
            title="Java Backend",
            company="B",
            description="",
            job_provider_id=1,
        )
        cls.vacancy_senior = Vacancy.objects.create(
            id="exclude-test-senior",
            title="Senior Python Engineer",
            company="C",
            description="",
            job_provider_id=1,
        )

    def test_parse_title_exclude_words(self) -> None:
        assert parse_title_exclude_words("Java, PHP") == ["Java", "PHP"]
        assert parse_title_exclude_words("Java; PHP") == ["Java", "PHP"]
        assert parse_title_exclude_words("  ") == []

    def _fixture_ids(self) -> set[str]:
        return {self.vacancy_python.id, self.vacancy_java.id, self.vacancy_senior.id}

    def test_apply_title_exclude_single_word(self) -> None:
        base = Vacancy.objects.filter(id__in=self._fixture_ids())
        qs = apply_title_exclude(base, "Java")
        assert set(qs.values_list("id", flat=True)) == {
            self.vacancy_python.id,
            self.vacancy_senior.id,
        }

    def test_apply_title_exclude_multiple_words(self) -> None:
        base = Vacancy.objects.filter(id__in=self._fixture_ids())
        qs = apply_title_exclude(base, "Java, Senior")
        assert set(qs.values_list("id", flat=True)) == {self.vacancy_python.id}

    def test_vacancy_admin_get_queryset(self) -> None:
        request = RequestFactory().get(
            "/admin/hhdata/vacancy/",
            {"title_exclude": "Java"},
        )
        model_admin = VacancyAdmin(Vacancy, None)
        qs = model_admin.get_queryset(request).filter(id__in=self._fixture_ids())
        assert set(qs.values_list("id", flat=True)) == {
            self.vacancy_python.id,
            self.vacancy_senior.id,
        }


class VacancyTitleExcludeChangelistTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        cls.config = SearchConfig.objects.create(alias="Exclude filter test")
        cls.match = Vacancy.objects.create(
            id="exclude-changelist-match",
            title="Python Developer",
            company="A",
            description="",
            job_provider_id=1,
        )
        cls.match.search_configs.add(cls.config)
        cls.excluded = Vacancy.objects.create(
            id="exclude-changelist-java",
            title="Java Developer",
            company="B",
            description="",
            job_provider_id=1,
        )
        cls.excluded.search_configs.add(cls.config)

    def test_title_exclude_does_not_reset_search_config_filter(self) -> None:
        request = RequestFactory().get(
            "/admin/hhdata/vacancy/",
            {
                "search_config": str(self.config.id),
                "dead": DEAD_FILTER_EXCLUDE,
                "blacklist": BLACKLIST_FILTER_EXCLUDE,
                "title_exclude": "Java",
            },
        )
        model_admin = VacancyAdmin(Vacancy, admin.site)
        changelist = model_admin.get_changelist_instance(request)
        ids = set(
            changelist.queryset.filter(
                id__in=[self.match.id, self.excluded.id]
            ).values_list("id", flat=True)
        )
        assert ids == {self.match.id}
