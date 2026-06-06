from typing import Any

from django.core.exceptions import ValidationError


def validate_playwright_cookies(value: Any) -> list[Any]:
    """Проверяет формат cookies для Playwright context.add_cookies()."""
    if value in (None, ""):
        return []

    if not isinstance(value, list):
        raise ValidationError("Значение должно быть JSON-массивом, например [] или [{...}, ...].")

    for index, item in enumerate(value):
        if not isinstance(item, dict):
            raise ValidationError(f"Элемент [{index}]: ожидается объект {{...}}, не {type(item).__name__}.")

        name = item.get("name")
        cookie_value = item.get("value")
        if not isinstance(name, str) or not name:
            raise ValidationError(f"Элемент [{index}]: поле name обязательно и должно быть строкой.")
        if not isinstance(cookie_value, str):
            raise ValidationError(f"Элемент [{index}] ({name}): поле value должно быть строкой.")

        has_url = isinstance(item.get("url"), str) and bool(item.get("url"))
        has_domain_path = (
            isinstance(item.get("domain"), str)
            and bool(item.get("domain"))
            and isinstance(item.get("path"), str)
            and item.get("path") != ""
        )
        if not has_url and not has_domain_path:
            raise ValidationError(
                f"Элемент [{index}] ({name}): укажите url или пару domain + path "
                "(формат cookies из Playwright)."
            )

    return value
