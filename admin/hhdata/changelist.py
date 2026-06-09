"""Changelist вакансий: параметры поиска, не являющиеся полями модели."""

from django.contrib.admin.views.main import ChangeList

from .vacancy_search import TITLE_EXCLUDE_PARAM


class VacancyChangeList(ChangeList):
    def get_filters_params(self, params=None):
        lookup_params = super().get_filters_params(params)
        lookup_params.pop(TITLE_EXCLUDE_PARAM, None)
        return lookup_params
