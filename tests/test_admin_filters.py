"""Тесты фильтров changelist админки."""

import os
import sys
from unittest.mock import MagicMock

import django
from django.test import RequestFactory, TestCase

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "admin"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "admin_site.settings")
django.setup()

from hhdata.admin import VacancyAdmin  # noqa: E402
from hhdata.filters import (  # noqa: E402
    BLACKLIST_FILTER_ALL,
    BLACKLIST_FILTER_EXCLUDE,
    BLACKLIST_FILTER_ONLY,
    DEAD_FILTER_ALL,
    DEAD_FILTER_EXCLUDE,
    DEAD_FILTER_ONLY,
    BlacklistFilter,
    DeadFilter,
)
from hhdata.models import SearchConfig, Vacancy  # noqa: E402


class AdminFiltersTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        cls.config = SearchConfig.objects.create(alias="Test")
        cls.active = Vacancy.objects.create(
            id="f1",
            title="Active",
            company="A",
            description="",
            job_provider_id=1,
        )
        cls.active.search_configs.add(cls.config)

        cls.blacklisted = Vacancy.objects.create(
            id="f2",
            title="Blacklisted",
            company="B",
            description="",
            blacklisted=True,
            job_provider_id=1,
        )
        cls.blacklisted.search_configs.add(cls.config)

        cls.dead = Vacancy.objects.create(
            id="f3",
            title="Dead",
            company="C",
            description="",
            dead=True,
            job_provider_id=1,
        )
        cls.dead.search_configs.add(cls.config)

    def _filter_queryset(self, filter_cls, param_value: str | None):
        request = RequestFactory().get("/admin/hhdata/vacancy/")
        flt = filter_cls(request, {}, Vacancy, MagicMock())
        flt.value = MagicMock(return_value=param_value)
        base = Vacancy.objects.filter(search_configs=self.config)
        return flt.queryset(request, base)

    def test_dead_filter_without_param_shows_all(self) -> None:
        assert self._filter_queryset(DeadFilter, None).count() == 3

    def test_dead_filter_exclude(self) -> None:
        qs = self._filter_queryset(DeadFilter, DEAD_FILTER_EXCLUDE)
        assert qs.count() == 2

    def test_dead_filter_only_dead(self) -> None:
        qs = self._filter_queryset(DeadFilter, DEAD_FILTER_ONLY)
        assert qs.count() == 1
        assert qs.get().id == "f3"

    def test_dead_filter_all(self) -> None:
        assert self._filter_queryset(DeadFilter, DEAD_FILTER_ALL).count() == 3

    def test_blacklist_filter_without_param_shows_all(self) -> None:
        assert self._filter_queryset(BlacklistFilter, None).count() == 3

    def test_blacklist_filter_exclude(self) -> None:
        qs = self._filter_queryset(BlacklistFilter, BLACKLIST_FILTER_EXCLUDE)
        assert qs.count() == 2

    def test_blacklist_filter_only_blacklisted(self) -> None:
        qs = self._filter_queryset(BlacklistFilter, BLACKLIST_FILTER_ONLY)
        assert qs.count() == 1
        assert qs.get().id == "f2"

    def test_blacklist_filter_all(self) -> None:
        assert self._filter_queryset(BlacklistFilter, BLACKLIST_FILTER_ALL).count() == 3


class VacancyChangelistRedirectTests(TestCase):
    def test_changelist_redirects_to_default_filters(self) -> None:
        request = RequestFactory().get("/admin/hhdata/vacancy/")
        model_admin = VacancyAdmin(Vacancy, None)
        response = model_admin.changelist_view(request)
        assert response.status_code == 302
        assert "dead=no" in response.url
        assert "blacklist=no" in response.url

    def test_changelist_redirect_adds_only_missing_defaults(self) -> None:
        request = RequestFactory().get(
            "/admin/hhdata/vacancy/",
            {"dead": "all", "search_config": "1"},
        )
        model_admin = VacancyAdmin(Vacancy, None)
        response = model_admin.changelist_view(request)
        assert response.status_code == 302
        assert "dead=all" in response.url
        assert "blacklist=no" in response.url
        assert "search_config=1" in response.url
