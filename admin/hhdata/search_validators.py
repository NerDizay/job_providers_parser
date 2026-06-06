from django.core.exceptions import ValidationError

from parser.search import (
    EXPERIENCE_VALUES,
    ALLOWED_SEARCH_FIELDS,
    parse_experience,
    parse_search_fields,
)


def validate_experience_field(value: str) -> str:
    try:
        parse_experience(value)
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc
    return value


def validate_search_fields_field(value: str) -> str:
    try:
        parse_search_fields(value)
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc
    return value


def validate_experience_choices(values: list[str]) -> list[str]:
    invalid = [value for value in values if value not in EXPERIENCE_VALUES]
    if invalid:
        raise ValidationError(
            f"Неизвестный опыт: {', '.join(invalid)}. "
            f"Допустимо: {', '.join(sorted(EXPERIENCE_VALUES))}"
        )
    return values


def validate_search_field_choices(values: list[str]) -> list[str]:
    if not values:
        raise ValidationError("Выберите хотя бы одно поле поиска")
    invalid = [value for value in values if value not in ALLOWED_SEARCH_FIELDS]
    if invalid:
        raise ValidationError(
            f"Неизвестные поля: {', '.join(invalid)}. "
            f"Допустимо: {', '.join(sorted(ALLOWED_SEARCH_FIELDS))}"
        )
    return values
