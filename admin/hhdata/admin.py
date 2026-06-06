from django import forms
from django.contrib import admin
from unfold.admin import ModelAdmin

from .models import CollectionStats, Cookies, Vacancy
from .validators import validate_playwright_cookies


class ReadOnlyAdminMixin:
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


@admin.register(Vacancy)
class VacancyAdmin(ReadOnlyAdminMixin, ModelAdmin):
    list_display = ("id", "title", "company", "responded", "created_at")
    list_filter = ("responded", "created_at")
    search_fields = ("id", "title", "company")
    readonly_fields = (
        "id",
        "title",
        "company",
        "description",
        "url",
        "salary",
        "responded",
        "responded_at",
        "created_at",
    )
    fieldsets = (
        (None, {"fields": ("id", "title", "company", "salary", "url")}),
        ("Текст", {"fields": ("description",)}),
        ("Отклик", {"fields": ("responded", "responded_at")}),
        ("Служебное", {"fields": ("created_at",)}),
    )


@admin.register(Cookies)
class CookiesAdmin(ModelAdmin):
    form = CookiesAdminForm
    list_display = ("id",)
    readonly_fields = ("id",)

    def has_add_permission(self, request) -> bool:
        return False

    def has_delete_permission(self, request, obj=None) -> bool:
        return False


@admin.register(CollectionStats)
class CollectionStatsAdmin(ReadOnlyAdminMixin, ModelAdmin):
    list_display = ("id", "total_found", "collected", "pages_parsed", "updated_at")
    readonly_fields = ("id", "total_found", "collected", "pages_parsed", "updated_at")
