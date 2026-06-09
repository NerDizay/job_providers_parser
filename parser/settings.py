"""Настройки проекта: .env, пути, URL и параметры поиска"""

from pathlib import Path
from typing import Optional

from environs import Env

from parser.browser import ProfileType

env = Env()
BASE_DIR = Path(__file__).parent.parent
env.read_env(BASE_DIR / ".env", override=True)

LOGS_DIR = BASE_DIR / "logs"

HH_EMAIL: Optional[str] = env.str("HH_EMAIL", None)
HH_PASSWORD: Optional[str] = env.str("HH_PASSWORD", None)

POSTGRES_HOST = env.str("POSTGRES_HOST", "localhost")
POSTGRES_PORT = env.int("POSTGRES_PORT", 5432)
POSTGRES_DATABASE = env.str("POSTGRES_DATABASE", "postgres")
POSTGRES_USER = env.str("POSTGRES_USER", "postgres")
POSTGRES_PASSWORD = env.str("POSTGRES_PASSWORD", "postgres")

MAX_PAGES = env.int("MAX_PAGES", 1)
USE_COOKIES = env.bool("USE_COOKIES", False)
BROWSER_HEADLESS = env.bool("BROWSER_HEADLESS", False)
LOG_VERBOSE = env.bool("LOG_VERBOSE", True)
RECORD_HAR = env.bool("RECORD_HAR", False)
HUMANIZER_PROFILE = ProfileType(env.str("HUMANIZER_PROFILE", ProfileType.SAFE.value))
APPLICATION_MODE = env.str("APPLICATION_MODE", "http")
APPLICATION_HTTP_DELAY = env.float("APPLICATION_HTTP_DELAY", 1.0)
STATUS_CHECK_COOLDOWN_HOURS = env.int("STATUS_CHECK_COOLDOWN_HOURS", 24)
CAPTCHA_WAIT_TIMEOUT_SECONDS = env.int("CAPTCHA_WAIT_TIMEOUT_SECONDS", 300)
CAPTCHA_POLL_INTERVAL_SECONDS = env.float("CAPTCHA_POLL_INTERVAL_SECONDS", 1.0)
DESCRIPTION_COLLECTION = env.str("DESCRIPTION_COLLECTION", "snippet")

HEADHUNTER_JOB_PROVIDER_NAME = "HeadHunter"

HH_BASE_URL = env.str("HH_BASE_URL", "https://hh.ru")
LOGIN_URL = f"{HH_BASE_URL}/account/login?role=applicant"
SEARCH_URL = f"{HH_BASE_URL}/search/vacancy"

# Режим recommendations: подборка вакансий под резюме (from=resumelist)
HH_RESUME_HASH: Optional[str] = env.str("HH_RESUME_HASH", None)
COLLECTION_MODE = env.str("COLLECTION_MODE", "search")


def ensure_logs_dir() -> None:
    LOGS_DIR.mkdir(exist_ok=True)
    (LOGS_DIR / "pages").mkdir(exist_ok=True)
    (LOGS_DIR / "har").mkdir(exist_ok=True)


def vacancy_url(vacancy_id: str) -> str:
    return f"{HH_BASE_URL}/vacancy/{vacancy_id}"
