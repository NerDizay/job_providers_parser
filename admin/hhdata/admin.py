from django.contrib import admin
from unfold.admin import ModelAdmin

from .models import CollectionStats, Cookies, Vacancy

@admin.register(Vacancy)
class VacancyAdmin(ModelAdmin):
    list_display = ("id", "title", "company", "responded", "created_at")
    search_fields = ("id", "title", "company")

@admin.register(Cookies)
class CookiesAdmin(ModelAdmin):
    list_display = ("id",)

@admin.register(CollectionStats)
class CollectionStatsAdmin(ModelAdmin):
    list_display = ("id", "total_found", "collected", "pages_parsed", "updated_at")
