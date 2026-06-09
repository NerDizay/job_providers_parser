"""Тесты отдельной настройки для подборки под резюме."""

import os
import sys

import django
from django.test import TestCase

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "admin"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "admin_site.settings")
django.setup()

from hhdata.models import SearchConfig  # noqa: E402


class SearchConfigSourceTests(TestCase):
    def test_recommendations_config_seeded(self) -> None:
        config = SearchConfig.objects.get(source=SearchConfig.Source.RECOMMENDATIONS)
        assert config.alias == "Подборка под резюме"
        assert config.is_active is False

    def test_recommendations_config_cannot_be_active(self) -> None:
        config = SearchConfig.objects.get(source=SearchConfig.Source.RECOMMENDATIONS)
        config.is_active = True
        config.save()
        config.refresh_from_db()
        assert config.is_active is False

    def test_only_one_recommendations_config_allowed(self) -> None:
        with self.assertRaises(Exception):
            SearchConfig.objects.create(
                source=SearchConfig.Source.RECOMMENDATIONS,
                alias="Дубликат",
                search_fields="name",
                cover_letter="Тест",
            )
