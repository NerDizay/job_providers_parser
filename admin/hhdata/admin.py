import json

from django import forms
from django.contrib import admin
from django.utils import timezone
from django.utils.html import format_html
from django.utils.safestring import SafeString
from unfold.admin import ModelAdmin
from unfold.contrib.filters.admin import RadioFilter

from .actions import respond_to_vacancies
from .filters import DateTimeRangeDateFilter
from .models import CollectionStats, Cookies, SearchConfig, Vacancy
from .search_validators import (
    validate_experience_choices,
    validate_search_field_choices,
)
from .validators import validate_playwright_cookies
from parser.search import (
    EXPERIENCE_LABELS,
    SEARCH_FIELD_LABELS,
    join_csv,
    parse_experience,
    parse_search_fields,
)


class AllColumnsLinksMixin:
    """Все колонки changelist ведут на страницу объекта."""

    def get_list_display_links(self, request, list_display):
        # Unfold при list_display_links=None не создаёт ссылки (в отличие от Django).
        return list(list_display)


class ReadOnlyAdminMixin(AllColumnsLinksMixin):
    def has_view_permission(self, request, obj=None) -> bool:
        return True

    def has_add_permission(self, request) -> bool:
        return False

    def has_change_permission(self, request, obj=None) -> bool:
        return False

    def has_delete_permission(self, request, obj=None) -> bool:
        return False


class CookiesAdminForm(forms.ModelForm):
    class Meta:
        model = Cookies
        fields = ("id", "value")

    def clean_value(self):
        return validate_playwright_cookies(self.cleaned_data.get("value"))


class SearchConfigAdminForm(forms.ModelForm):
    experience = forms.MultipleChoiceField(
        label="Опыт",
        choices=[(value, label) for value, label in EXPERIENCE_LABELS.items()],
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )
    search_fields = forms.MultipleChoiceField(
        label="Искать в",
        choices=[(value, label) for value, label in SEARCH_FIELD_LABELS.items()],
        required=True,
        widget=forms.CheckboxSelectMultiple,
    )

    class Meta:
        model = SearchConfig
        fields = ("id", "text", "excluded_text", "salary", "experience", "search_fields", "cover_letter")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.initial["experience"] = parse_experience(self.instance.experience)
            self.initial["search_fields"] = parse_search_fields(self.instance.search_fields)

    def clean_experience(self):
        values = self.cleaned_data.get("experience") or []
        return validate_experience_choices(values)

    def clean_search_fields(self):
        return validate_search_field_choices(self.cleaned_data.get("search_fields") or [])

    def clean_cover_letter(self):
        value = (self.cleaned_data.get("cover_letter") or "").strip()
        if not value:
            raise forms.ValidationError("Сопроводительное письмо не может быть пустым")
        return value

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.experience = join_csv(self.cleaned_data.get("experience") or [])
        instance.search_fields = join_csv(self.cleaned_data["search_fields"])
        if commit:
            instance.save()
        return instance


class RespondedFilter(RadioFilter):
    title = "Отклик"
    parameter_name = "has_responded"

    def lookups(self, request, model_admin):
        return (("yes", "Есть"), ("no", "Нет"))

    def queryset(self, request, queryset):
        if self.value() == "yes":
            return queryset.filter(responded="responded")
        if self.value() == "no":
            return queryset.exclude(responded="responded")
        return queryset


class VacancyAdminForm(forms.ModelForm):
    has_responded = forms.BooleanField(label="Отклик отправлен", required=False)

    class Meta:
        model = Vacancy
        fields = ("responded_at",)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields["has_responded"].initial = self.instance.responded == "responded"

    def save(self, commit=True):
        instance = super().save(commit=False)
        if self.cleaned_data.get("has_responded"):
            instance.responded = "responded"
            if instance.responded_at is None:
                instance.responded_at = timezone.now()
        else:
            instance.responded = None
            instance.responded_at = None
        if commit:
            instance.save()
        return instance


@admin.register(Vacancy)
class VacancyAdmin(ReadOnlyAdminMixin, ModelAdmin):
    form = VacancyAdminForm
    actions = (respond_to_vacancies,)
    list_filter_submit = True
    list_display = (
        "id",
        "title",
        "company",
        "salary",
        "responded_display",
        "responded_at_display",
        "created_at",
    )
    list_filter = (RespondedFilter, ("created_at", DateTimeRangeDateFilter))
    list_filter_options = {
        "has_responded": {
            "label": "Отклик",
        },
        "created_at": {
            "label": "Дата создания",
        },
    }
    search_fields = ("id", "title", "company")
    readonly_fields = (
        "id",
        "title",
        "company",
        "description",
        "url_link",
        "salary",
        "created_at",
    )
    fieldsets = (
        (None, {"fields": ("id", "title", "company", "salary", "url_link")}),
        ("Текст", {"fields": ("description",)}),
        ("Отклик", {"fields": ("has_responded", "responded_at")}),
        ("Служебное", {"fields": ("created_at",)}),
    )

    def has_change_permission(self, request, obj=None) -> bool:
        return True

    def has_delete_permission(self, request, obj=None) -> bool:
        return True

    @admin.display(description="Отклик")
    def responded_display(self, obj: Vacancy) -> SafeString:
        if obj.responded == "responded":
            return format_html(
                '<span style="color: #22c55e; font-size: 1.25em;" title="Отклик отправлен">{}</span>',
                "✓",
            )
        return format_html('<span style="color: #9ca3af;">{}</span>', "—")

    @admin.display(description="Ссылка")
    def url_link(self, obj: Vacancy) -> SafeString:
        if not obj.url:
            return format_html('<span style="color: #9ca3af;">{}</span>', "—")
        return format_html(
            '<a href="{}" target="_blank" rel="noopener noreferrer" '
            'style="color: #2563eb; text-decoration: underline;">{}</a>',
            obj.url,
            obj.url,
        )

    @admin.display(description="Время отклика", ordering="responded_at")
    def responded_at_display(self, obj: Vacancy) -> str:
        if obj.responded_at is None:
            return "—"
        return timezone.localtime(obj.responded_at).strftime("%d.%m.%Y %H:%M")


@admin.register(Cookies)
class CookiesAdmin(AllColumnsLinksMixin, ModelAdmin):
    form = CookiesAdminForm
    list_display = ("id", "value_display")
    readonly_fields = ("id",)

    @admin.display(description="Значение")
    def value_display(self, obj: Cookies) -> str:
        text = json.dumps(obj.value, ensure_ascii=False)
        if len(text) <= 80:
            return text
        return f"{text[:80]}…"

    def has_add_permission(self, request) -> bool:
        return False

    def has_delete_permission(self, request, obj=None) -> bool:
        return False


@admin.register(CollectionStats)
class CollectionStatsAdmin(ReadOnlyAdminMixin, ModelAdmin):
    list_display = ("id", "total_found", "collected", "pages_parsed", "updated_at")
    readonly_fields = ("id", "total_found", "collected", "pages_parsed", "updated_at")


@admin.register(SearchConfig)
class SearchConfigAdmin(AllColumnsLinksMixin, ModelAdmin):
    form = SearchConfigAdminForm
    list_display = (
        "id",
        "text",
        "excluded_text_short",
        "salary",
        "experience_display",
        "search_fields_display",
        "cover_letter_short",
    )
    readonly_fields = ("id",)

    @admin.display(description="Исключить")
    def excluded_text_short(self, obj: SearchConfig) -> str:
        text = obj.excluded_text or ""
        if len(text) <= 60:
            return text
        return f"{text[:60]}…"

    @admin.display(description="Опыт")
    def experience_display(self, obj: SearchConfig) -> str:
        try:
            values = parse_experience(obj.experience or "")
        except ValueError:
            return obj.experience or "—"
        if not values:
            return "—"
        return ", ".join(EXPERIENCE_LABELS.get(value, value) for value in values)

    @admin.display(description="Искать в")
    def search_fields_display(self, obj: SearchConfig) -> str:
        try:
            values = parse_search_fields(obj.search_fields or "")
        except ValueError:
            return obj.search_fields or "—"
        return ", ".join(SEARCH_FIELD_LABELS.get(value, value) for value in values)

    @admin.display(description="Сопроводительное")
    def cover_letter_short(self, obj: SearchConfig) -> str:
        text = obj.cover_letter or ""
        if len(text) <= 50:
            return text
        return f"{text[:50]}…"

    def has_add_permission(self, request) -> bool:
        return False

    def has_delete_permission(self, request, obj=None) -> bool:
        return False
