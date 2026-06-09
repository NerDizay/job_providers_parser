"""Фильтры changelist для админки."""

from collections.abc import Iterator
from datetime import datetime, time

from django.contrib import admin
from django.contrib.admin.views.main import ChangeList
from django.core.exceptions import ValidationError
from django.db.models import QuerySet
from django.db.models.fields import DateTimeField
from django.forms import DateField
from django.http import HttpRequest
from django.utils import timezone

from unfold.contrib.filters.admin import RadioFilter
from unfold.contrib.filters.forms import RangeDateForm


def param_text(value: str | list[str] | None) -> str | None:
    if isinstance(value, list):
        value = value[-1] if value else None
    return value if isinstance(value, str) else None


def parse_admin_date(value: str | list[str] | None):
    text = param_text(value)
    if not text:
        return None
    try:
        return DateField().to_python(text)
    except ValidationError:
        return None


class DateTimeRangeDateFilter(admin.FieldListFilter):
    """Диапазон дат с календарём для DateTimeField (фильтрация по дате без времени)."""

    request = None
    parameter_name = None
    form_class = RangeDateForm
    template = "hhdata/filters/date_range.html"

    def __init__(self, field, request, params, model, model_admin, field_path):
        self.parameter_name = field_path
        super().__init__(field, request, params, model, model_admin, field_path)
        if not isinstance(field, DateTimeField):
            raise TypeError(
                f"Class {type(self.field)} is not supported for {self.__class__.__name__}."
            )
        self.request = request
        for key in self.expected_parameters():
            if key in self.used_parameters:
                self.used_parameters[key] = param_text(self.used_parameters[key])

    def queryset(self, request: HttpRequest, queryset: QuerySet) -> QuerySet:
        filters: dict[str, datetime] = {}

        value_from = self.used_parameters.get(f"{self.parameter_name}_from")
        date_from = parse_admin_date(value_from)
        if date_from is not None:
            filters[f"{self.parameter_name}__gte"] = timezone.make_aware(
                datetime.combine(date_from, time.min)
            )

        value_to = self.used_parameters.get(f"{self.parameter_name}_to")
        date_to = parse_admin_date(value_to)
        if date_to is not None:
            filters[f"{self.parameter_name}__lte"] = timezone.make_aware(
                datetime.combine(date_to, time.max)
            )

        if not filters:
            return queryset

        return queryset.filter(**filters)

    def expected_parameters(self) -> list[str]:
        return [
            f"{self.parameter_name}_from",
            f"{self.parameter_name}_to",
        ]

    def choices(self, changelist: ChangeList) -> Iterator:
        yield {
            "request": self.request,
            "parameter_name": self.parameter_name,
            "form": self.form_class(
                name=self.parameter_name,
                data={
                    f"{self.parameter_name}_from": self.used_parameters.get(
                        f"{self.parameter_name}_from"
                    )
                    or None,
                    f"{self.parameter_name}_to": self.used_parameters.get(
                        f"{self.parameter_name}_to"
                    )
                    or None,
                },
            ),
        }


DEAD_FILTER_EXCLUDE = "no"
DEAD_FILTER_ONLY = "yes"
DEAD_FILTER_ALL = "all"

BLACKLIST_FILTER_EXCLUDE = "no"
BLACKLIST_FILTER_ONLY = "yes"
BLACKLIST_FILTER_ALL = "all"

EMPLOYER_RESPONSE_NO_REJECTION = "no_rejection"


def default_vacancy_list_filters() -> dict[str, str]:
    return {
        "dead": DEAD_FILTER_EXCLUDE,
        "blacklist": BLACKLIST_FILTER_EXCLUDE,
    }


class DeadFilter(RadioFilter):
    title = "Недоступность"
    parameter_name = "dead"

    def lookups(self, request, model_admin):
        return (
            (DEAD_FILTER_EXCLUDE, "Без недоступных"),
            (DEAD_FILTER_ONLY, "Недоступные"),
            (DEAD_FILTER_ALL, "Все"),
        )

    def queryset(self, request, queryset):
        value = self.value()
        if not value:
            return queryset
        if value == DEAD_FILTER_ALL:
            return queryset
        if value == DEAD_FILTER_ONLY:
            return queryset.filter(dead=True)
        return queryset.filter(dead=False)


class BlacklistFilter(RadioFilter):
    title = "Чёрный список"
    parameter_name = "blacklist"

    def lookups(self, request, model_admin):
        return (
            (BLACKLIST_FILTER_EXCLUDE, "Без чёрного списка"),
            (BLACKLIST_FILTER_ONLY, "Из чёрного списка"),
            (BLACKLIST_FILTER_ALL, "Все"),
        )

    def queryset(self, request, queryset):
        value = self.value()
        if not value:
            return queryset
        if value == BLACKLIST_FILTER_ALL:
            return queryset
        if value == BLACKLIST_FILTER_ONLY:
            return queryset.filter(blacklisted=True)
        return queryset.filter(blacklisted=False)
