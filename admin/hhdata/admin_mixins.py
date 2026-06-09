from urllib.parse import urlencode

from django.http import HttpRequest


class PreserveChangelistFiltersMixin:
    """Сохраняет фильтры changelist после Save на странице редактирования."""

    change_form_before_template = "hhdata/admin/preserve_changelist_filters.html"

    def render_change_form(self, request, context, add=False, change=False, form_url="", obj=None):
        context["changelist_filters"] = request.GET.get("_changelist_filters") or request.POST.get(
            "_changelist_filters", ""
        )
        return super().render_change_form(
            request, context, add=add, change=change, form_url=form_url, obj=obj
        )

    def get_preserved_filters(self, request: HttpRequest) -> str:
        preserved = super().get_preserved_filters(request)
        if preserved or not self.preserve_filters:
            return preserved

        changelist_filters = request.POST.get("_changelist_filters")
        if changelist_filters:
            return urlencode({"_changelist_filters": changelist_filters})
        return ""
