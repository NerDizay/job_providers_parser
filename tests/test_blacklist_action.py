"""Тесты action «В чёрный список»."""

import os
import sys

import django
from django.test import TestCase

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "admin"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "admin_site.settings")
django.setup()

from hhdata.blacklist import blacklist_vacancy_queryset  # noqa: E402
from hhdata.models import BlacklistedCompany, Vacancy  # noqa: E402


class BlacklistActionTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        cls.vacancy_a = Vacancy.objects.create(
            id="bl-1",
            title="Python dev",
            company="Bad Corp",
            description="",
            job_provider_id=1,
        )
        cls.vacancy_b = Vacancy.objects.create(
            id="bl-2",
            title="Go dev",
            company="Bad Corp",
            description="",
            job_provider_id=1,
        )
        cls.already_blacklisted = Vacancy.objects.create(
            id="bl-4",
            title="Old bad",
            company="Old Corp",
            description="",
            blacklisted=True,
            job_provider_id=1,
        )

    def test_blacklist_vacancy_queryset_marks_only_selected(self) -> None:
        companies_before = BlacklistedCompany.objects.count()
        queryset = Vacancy.objects.filter(id__in=["bl-1", "bl-2"])
        updated, already = blacklist_vacancy_queryset(queryset)

        assert updated == 2
        assert already == 0
        assert BlacklistedCompany.objects.count() == companies_before
        assert Vacancy.objects.filter(id__in=["bl-1", "bl-2"], blacklisted=True).count() == 2

    def test_blacklist_does_not_touch_unselected_vacancies(self) -> None:
        blacklist_vacancy_queryset(Vacancy.objects.filter(id="bl-1"))

        assert Vacancy.objects.get(id="bl-1").blacklisted is True
        assert Vacancy.objects.get(id="bl-2").blacklisted is False

    def test_blacklist_skips_already_blacklisted(self) -> None:
        queryset = Vacancy.objects.filter(id__in=["bl-1", "bl-4"])
        updated, already = blacklist_vacancy_queryset(queryset)

        assert updated == 1
        assert already == 1
