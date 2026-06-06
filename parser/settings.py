"""Настройки проекта: .env, пути, URL и параметры поиска"""

from pathlib import Path
from typing import Optional
from urllib.parse import urlencode

from environs import Env

from parser.browser import ProfileType

env = Env()
BASE_DIR = Path(__file__).parent.parent
env.read_env(BASE_DIR / ".env")

LOGS_DIR = BASE_DIR / "logs"

HH_EMAIL: Optional[str] = env.str("HH_EMAIL", None)
HH_PASSWORD: Optional[str] = env.str("HH_PASSWORD", None)

POSTGRES_HOST = env.str("POSTGRES_HOST", "localhost")
POSTGRES_PORT = env.int("POSTGRES_PORT", 5432)
POSTGRES_DATABASE = env.str("POSTGRES_DATABASE", "postgres")
POSTGRES_USER = env.str("POSTGRES_USER", "postgres")
POSTGRES_PASSWORD = env.str("POSTGRES_PASSWORD", "postgres")

MAX_PAGES = env.int("MAX_PAGES", 1)
BROWSER_HEADLESS = env.bool("BROWSER_HEADLESS", False)
LOG_VERBOSE = env.bool("LOG_VERBOSE", True)
HUMANIZER_PROFILE = ProfileType(env.str("HUMANIZER_PROFILE", ProfileType.SAFE.value))

HH_BASE_URL = "https://hh.ru"
LOGIN_URL = f"{HH_BASE_URL}/account/login?role=applicant"
SEARCH_URL = f"{HH_BASE_URL}/search/vacancy"

SEARCH_PARAMS = {
    "text": "Python",
    "excluded_text": (
        "Data Scientist,DevOps,Machine Learning,1С,BigData,Java,PHP,QA,"
        "Golang,Go,C++,C/C++,Rust/C++,Тестировщик"
    ),
    "salary": "200000",
    "ored_clusters": "true",
    "experience": "between3And6",
    "enable_snippets": "true",
    "work_format": "REMOTE",
    "hhtmFrom": "vacancy_search_list",
    "hhtmFromLabel": "vacancy_search_line",
    "page": "0",
}

SEARCH_FIELDS = ["name", "company_name", "description"]

DEFAULT_COVER_LETTER = (
    "Здравствуйте! Меня заинтересовала ваша вакансия. Буду рад обсудить детали."
)


def ensure_logs_dir() -> None:
    LOGS_DIR.mkdir(exist_ok=True)
    (LOGS_DIR / "pages").mkdir(exist_ok=True)
    (LOGS_DIR / "har").mkdir(exist_ok=True)


def build_search_url() -> str:
    query_params = list(SEARCH_PARAMS.items())
    query_params.extend(("search_field", field) for field in SEARCH_FIELDS)
    return f"{SEARCH_URL}?{urlencode(query_params, doseq=True)}"


def vacancy_url(vacancy_id: str) -> str:
    return f"{HH_BASE_URL}/vacancy/{vacancy_id}"
