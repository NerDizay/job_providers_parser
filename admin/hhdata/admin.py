import json

from django import forms
from django.contrib import admin
from django.http import HttpResponseRedirect
from django.utils import timezone
from django.utils.html import format_html
from django.utils.safestring import SafeString
from unfold.admin import ModelAdmin
from unfold.contrib.filters.admin import RadioFilter

from .actions import blacklist_vacancies, check_vacancy_status, respond_to_vacancies
from .admin_mixins import PreserveChangelistFiltersMixin
from .filters import (
    BlacklistFilter,
    DateTimeRangeDateFilter,
    DeadFilter,
    EMPLOYER_RESPONSE_NO_REJECTION,
    default_vacancy_list_filters,
)
from .models import (
    BlacklistedCompany,
    CollectionStats,
    Company,
    CompanySite,
    Cookies,
    EmployerResponse,
    JobProvider,
    RequiredAction,
    SearchConfig,
    Vacancy,
)
from .search_validators import (
    validate_experience_choices,
    validate_search_field_choices,
)
from .validators import validate_playwright_cookies
from .vacancy_list_filters import (
    VACANCY_LIST_FILTER_LABELS,
    VACANCY_LIST_FILTER_ORDER,
)
from .changelist import VacancyChangeList
from .vacancy_search import TITLE_EXCLUDE_PARAM, apply_title_exclude
from .vacancy_stats import build_collection_stats_table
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
        fields = (
            "alias",
            "source",
            "is_active",
            "text",
            "excluded_text",
            "salary",
            "experience",
            "search_fields",
            "cover_letter",
        )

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

    def clean(self):
        cleaned_data = super().clean()
        source = cleaned_data.get("source")
        if source == SearchConfig.Source.RECOMMENDATIONS:
            if cleaned_data.get("is_active"):
                raise forms.ValidationError(
                    "Подборка под резюме не может быть активной настройкой поиска"
                )
            queryset = SearchConfig.objects.filter(source=SearchConfig.Source.RECOMMENDATIONS)
            if self.instance.pk:
                queryset = queryset.exclude(pk=self.instance.pk)
            if queryset.exists():
                raise forms.ValidationError(
                    "Настройка подборки под резюме уже существует"
                )
        return cleaned_data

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


class EmployerResponseFilter(RadioFilter):
    title = "Обратная связь"
    parameter_name = "employer_response"

    def lookups(self, request, model_admin):
        return (
            (str(EmployerResponse.INVITED), "Приглашение"),
            (str(EmployerResponse.REJECTED), "Отказ"),
            (str(EmployerResponse.UNKNOWN), "Не указано"),
            (EMPLOYER_RESPONSE_NO_REJECTION, "Без отказов"),
        )

    def queryset(self, request, queryset):
        value = self.value()
        if not value:
            return queryset
        if value == EMPLOYER_RESPONSE_NO_REJECTION:
            return queryset.filter(
                employer_response__in=(
                    EmployerResponse.INVITED,
                    EmployerResponse.UNKNOWN,
                )
            )
        return queryset.filter(employer_response=int(value))


class VacancyAdminForm(forms.ModelForm):
    has_responded = forms.BooleanField(label="Отклик отправлен", required=False)
    employer_response = forms.TypedChoiceField(
        label="Пригл./Отказ",
        choices=EmployerResponse.choices,
        coerce=int,
        required=False,
        initial=EmployerResponse.UNKNOWN,
        widget=forms.RadioSelect,
    )

    class Meta:
        model = Vacancy
        fields = ("responded_at", "employer_response", "blacklisted")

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


class SearchConfigFilter(RadioFilter):
    title = "Настройки поиска"
    parameter_name = "search_config"

    def lookups(self, request, model_admin):
        for config in SearchConfig.objects.all().order_by("id"):
            yield (str(config.pk), config.display_name)

    def queryset(self, request, queryset):
        if self.value():
            return queryset.filter(search_configs__id=self.value()).distinct()
        return queryset


class JobProviderFilter(RadioFilter):
    title = "Job-провайдер"
    parameter_name = "job_provider"

    def lookups(self, request, model_admin):
        for provider in JobProvider.objects.all().order_by("name"):
            yield (str(provider.pk), provider.name)

    def queryset(self, request, queryset):
        if self.value():
            return queryset.filter(job_provider_id=self.value())
        return queryset


VACANCY_FILTER_REGISTRY = {
    "search_config": SearchConfigFilter,
    "has_responded": RespondedFilter,
    "employer_response": EmployerResponseFilter,
    "job_provider": JobProviderFilter,
    "created_at": ("created_at", DateTimeRangeDateFilter),
    "blacklist": BlacklistFilter,
    "dead": DeadFilter,
}


@admin.register(Vacancy)
class VacancyAdmin(PreserveChangelistFiltersMixin, ReadOnlyAdminMixin, ModelAdmin):
    form = VacancyAdminForm
    change_list_template = "admin/hhdata/vacancy/change_list.html"
    actions = (respond_to_vacancies, check_vacancy_status, blacklist_vacancies)
    list_filter_submit = True
    list_display = (
        "id_display",
        "title",
        "company",
        "salary",
        "responded_display",
        "responded_at_display",
        "employer_response_display",
        "created_at",
    )
    list_filter = tuple(
        VACANCY_FILTER_REGISTRY[key] for key in VACANCY_LIST_FILTER_ORDER
    )
    list_filter_options = {
        key: {"label": VACANCY_LIST_FILTER_LABELS[key]}
        for key in VACANCY_LIST_FILTER_ORDER
    }
    search_fields = ("id", "title", "company")
    search_help_text = "ID, название, компания"

    def get_changelist(self, request, **kwargs):
        return VacancyChangeList

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        return apply_title_exclude(queryset, request.GET.get(TITLE_EXCLUDE_PARAM, ""))

    readonly_fields = (
        "id",
        "title",
        "company",
        "description",
        "url_link",
        "salary",
        "search_configs_display",
        "required_action",
        "dead",
        "status_checked_at",
        "created_at",
    )
    fieldsets = (
        (None, {"fields": ("id", "title", "company", "salary", "url_link")}),
        ("Текст", {"fields": ("description",)}),
        (
            "Отклик",
            {
                "fields": (
                    "has_responded",
                    "responded_at",
                    "employer_response",
                    "status_checked_at",
                    "blacklisted",
                )
            },
        ),
        ("Поиск", {"fields": ("search_configs_display",)}),
        ("Служебное", {"fields": ("created_at",)}),
    )

    class Media:
        css = {"all": ("hhdata/vacancy_row_colors.css",)}
        js = ("hhdata/vacancy_row_colors.js",)

    def has_change_permission(self, request, obj=None) -> bool:
        return True

    def has_delete_permission(self, request, obj=None) -> bool:
        return True

    def changelist_view(self, request, extra_context=None):
        defaults = default_vacancy_list_filters()
        missing = [key for key in defaults if key not in request.GET]
        if missing:
            params = request.GET.copy()
            for key in missing:
                params[key] = defaults[key]
            return HttpResponseRedirect(f"{request.path}?{params.urlencode()}")
        return super().changelist_view(request, extra_context=extra_context)

    @admin.display(description="ID", ordering="id")
    def id_display(self, obj: Vacancy) -> SafeString:
        if obj.required_action != RequiredAction.NONE:
            return format_html(
                '<span class="vacancy-row-action-required"></span>{}',
                obj.id,
            )
        if obj.employer_response == EmployerResponse.INVITED:
            return format_html(
                '<span class="vacancy-row-invited"></span>{}',
                obj.id,
            )
        if obj.employer_response == EmployerResponse.REJECTED:
            return format_html(
                '<span class="vacancy-row-rejected"></span>{}',
                obj.id,
            )
        return format_html("{}", obj.id)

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

    @admin.display(description="Пригл./Отказ", ordering="employer_response")
    def employer_response_display(self, obj: Vacancy) -> SafeString:
        if obj.employer_response == EmployerResponse.INVITED:
            return format_html(
                '<span style="color: #22c55e; font-size: 1.25em;" title="Приглашение">{}</span>',
                "✓",
            )
        if obj.employer_response == EmployerResponse.REJECTED:
            return format_html(
                '<span style="color: #ef4444; font-size: 1.25em;" title="Отказ">{}</span>',
                "✗",
            )
        return ""

    @admin.display(description="Настройки поиска")
    def search_configs_display(self, obj: Vacancy) -> str:
        names = [config.display_name for config in obj.search_configs.all()]
        return ", ".join(names) if names else "—"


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
class CollectionStatsAdmin(ModelAdmin):
    change_list_template = "hhdata/admin/collection_stats_changelist.html"

    class Media:
        css = {"all": ("hhdata/collection_stats.css",)}

    def get_list_display(self, request):
        return ()

    def get_list_display_links(self, request, list_display):
        return None

    def get_queryset(self, request):
        return CollectionStats.objects.none()

    def has_add_permission(self, request) -> bool:
        return False

    def has_change_permission(self, request, obj=None) -> bool:
        return False

    def has_delete_permission(self, request, obj=None) -> bool:
        return False

    def changelist_view(self, request, extra_context=None):
        extra_context = extra_context or {}
        extra_context["collection_stats_rows"] = build_collection_stats_table()
        return super().changelist_view(request, extra_context=extra_context)


@admin.register(SearchConfig)
class SearchConfigAdmin(AllColumnsLinksMixin, ModelAdmin):
    form = SearchConfigAdminForm
    list_display = (
        "id",
        "alias",
        "source",
        "is_active",
        "text",
        "excluded_text_short",
        "salary",
        "experience_display",
        "search_fields_display",
        "cover_letter_short",
    )
    list_filter = ("source", "is_active")
    search_fields = ("alias", "text")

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


@admin.register(JobProvider)
class JobProviderAdmin(AllColumnsLinksMixin, ModelAdmin):
    list_display = ("name", "url", "description_short")
    search_fields = ("name", "description")

    @admin.display(description="Описание")
    def description_short(self, obj: JobProvider) -> str:
        text = obj.description or ""
        if len(text) <= 80:
            return text
        return f"{text[:80]}…"


class CompanySiteInline(admin.TabularInline):
    model = CompanySite
    extra = 1


@admin.register(Company)
class CompanyAdmin(AllColumnsLinksMixin, ModelAdmin):
    list_display = ("name", "created_at")
    search_fields = ("name", "description")
    inlines = (CompanySiteInline,)


@admin.register(BlacklistedCompany)
class BlacklistedCompanyAdmin(AllColumnsLinksMixin, ModelAdmin):
    list_display = ("name", "created_at")
    search_fields = ("name",)
