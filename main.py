"""Точка входа в приложение hh.ru parser"""

import argparse
import asyncio
import sys
import traceback

from parser.errors import RunError
from parser.settings import BROWSER_HEADLESS, HUMANIZER_PROFILE, LOG_VERBOSE, MAX_PAGES
from parser.browser import ProfileType
from parser.steps import ApplicationErrorStrategy, Runner, RunOptions
from parser.logger import Logger


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="HH.ru parser с автоматическими откликами")
    parser.add_argument(
        "--use-cookies",
        action="store_true",
        help="Использовать сохранённые cookies",
    )
    parser.add_argument(
        "--click",
        action="store_true",
        help="Автоматические отклики после парсинга",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=None,
        metavar="N",
        help="Количество страниц поиска (переопределяет MAX_PAGES из .env)",
    )
    parser.add_argument(
        "--headless",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Запуск браузера в headless режиме",
    )
    parser.add_argument(
        "--profile",
        choices=[profile.value for profile in ProfileType],
        default=None,
        help="Профиль PageHumanizer (переопределяет HUMANIZER_PROFILE из .env)",
    )
    parser.add_argument(
        "--continue-on-error",
        action="store_true",
        help="Продолжать отклики после ошибки на одной вакансии",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Меньше вывода в терминал (полный лог в logs/run_*.log)",
    )
    return parser.parse_args()


async def main() -> None:
    args = parse_args()

    if args.max_pages is not None:
        max_pages = args.max_pages
    else:
        max_pages = MAX_PAGES

    if args.headless is not None:
        headless = args.headless
    else:
        headless = BROWSER_HEADLESS

    if args.profile is not None:
        profile = ProfileType(args.profile)
    else:
        profile = HUMANIZER_PROFILE

    if args.continue_on_error:
        application_error_strategy = ApplicationErrorStrategy.CONTINUE
    else:
        application_error_strategy = ApplicationErrorStrategy.FAIL_FAST

    quiet = args.quiet or not LOG_VERBOSE

    options = RunOptions(
        max_pages=max_pages,
        headless=headless,
        profile=profile,
        use_cookies=args.use_cookies,
        do_clicks=args.click,
        application_error_strategy=application_error_strategy,
        quiet=quiet,
    )
    await Runner(options).run()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except RunError:
        sys.exit(1)
    except Exception as e:
        Logger.error(f"Критическая ошибка: {e}")
        traceback.print_exc()
        sys.exit(1)
