"""Параметры поиска вакансий на hh.ru."""

from dataclasses import dataclass
from enum import Enum
from typing import Optional
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

from parser.settings import SEARCH_URL


class Experience(str, Enum):
    NO_EXPERIENCE = "noExperience"
    BETWEEN_1_AND_3 = "between1And3"
    BETWEEN_3_AND_6 = "between3And6"
    MORE_THAN_6 = "moreThan6"


EXPERIENCE_VALUES = frozenset(item.value for item in Experience)

EXPERIENCE_LABELS: dict[str, str] = {
    Experience.NO_EXPERIENCE.value: "Нет опыта",
    Experience.BETWEEN_1_AND_3.value: "1–3 года",
    Experience.BETWEEN_3_AND_6.value: "3–6 лет",
    Experience.MORE_THAN_6.value: "Более 6 лет",
}

ALLOWED_SEARCH_FIELDS = frozenset({"name", "company_name", "description"})

SEARCH_FIELD_LABELS: dict[str, str] = {
    "name": "Название",
    "company_name": "Компания",
    "description": "Описание",
}

FIXED_SEARCH_PARAMS: dict[str, str] = {
    "ored_clusters": "true",
    "enable_snippets": "true",
    "work_format": "REMOTE",
    "hhtmFrom": "vacancy_search_list",
    "hhtmFromLabel": "vacancy_search_line",
    "page": "0",
}

DEFAULT_EXCLUDED_TEXT = (
    "Data Scientist,DevOps,Machine Learning,1С,BigData,Java,PHP,QA,"
    "Golang,Go,C++,C/C++,Rust/C++,Тестировщик,ML Engineer,ML-инженер,аналитик,администратор"
)

DEFAULT_COVER_LETTER = (
    "Здравствуйте! Меня заинтересовала ваша вакансия. Буду рад обсудить детали."
)


@dataclass
class SearchConfig:
    text: str
    excluded_text: str
    salary: Optional[str]
    experience: list[str]
    search_fields: list[str]
    cover_letter: str


def _parse_csv(raw: str, *, allowed: frozenset[str], field_name: str) -> list[str]:
    if not raw or not str(raw).strip():
        return []

    parts = [part.strip() for part in str(raw).split(",") if part.strip()]
    invalid = [part for part in parts if part not in allowed]
    if invalid:
        raise ValueError(
            f"Неизвестные значения {field_name}: {', '.join(invalid)}. "
            f"Допустимо: {', '.join(sorted(allowed))}"
        )

    unique: list[str] = []
    seen: set[str] = set()
    for part in parts:
        if part not in seen:
            seen.add(part)
            unique.append(part)
    return unique


def parse_experience(raw: str) -> list[str]:
    return _parse_csv(raw, allowed=EXPERIENCE_VALUES, field_name="experience")


def parse_search_fields(raw: str) -> list[str]:
    values = _parse_csv(raw, allowed=ALLOWED_SEARCH_FIELDS, field_name="search_fields")
    if not values:
        raise ValueError("search_fields не может быть пустым")
    return values


def join_csv(values: list[str]) -> str:
    return ",".join(values)


def build_search_config(
    *,
    text: str,
    excluded_text: str,
    salary: Optional[str],
    experience: str,
    search_fields: str,
    cover_letter: str,
) -> SearchConfig:
    normalized_salary = salary.strip() if salary else None
    if normalized_salary == "":
        normalized_salary = None
    normalized_cover_letter = cover_letter.strip()
    if not normalized_cover_letter:
        raise ValueError("cover_letter не может быть пустым")
    return SearchConfig(
        text=text,
        excluded_text=excluded_text,
        salary=normalized_salary,
        experience=parse_experience(experience),
        search_fields=parse_search_fields(search_fields),
        cover_letter=normalized_cover_letter,
    )


def build_search_url(config: SearchConfig, *, search_url: str = SEARCH_URL) -> str:
    query_params: list[tuple[str, str]] = [
        ("text", config.text),
        ("excluded_text", config.excluded_text),
    ]

    if config.salary:
        query_params.append(("salary", config.salary))

    for experience in config.experience:
        query_params.append(("experience", experience))

    query_params.extend(FIXED_SEARCH_PARAMS.items())

    for field in config.search_fields:
        query_params.append(("search_field", field))

    return f"{search_url}?{urlencode(query_params, doseq=True)}"


def build_resume_recommendations_url(
    resume_hash: str,
    *,
    search_url: str = SEARCH_URL,
) -> str:
    """URL подборки вакансий под резюме (hh.ru: resume + from=resumelist)."""
    query = urlencode(
        {
            "resume": resume_hash,
            "from": "resumelist",
        }
    )
    return f"{search_url}?{query}"


def search_page_url(url: str, page: int) -> str:
    """URL страницы выдачи с 0-based индексом page (hh.ru: 0 — первая страница)."""
    parsed = urlparse(url)
    params = parse_qs(parsed.query, keep_blank_values=True)
    params["page"] = [str(page)]
    query = urlencode(params, doseq=True)
    return urlunparse(parsed._replace(query=query))
