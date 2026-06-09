"""Точка входа в приложение hh.ru parser"""

import argparse
import asyncio
import sys
import traceback

from parser.errors import RunError
from parser.settings import (
    APPLICATION_MODE,
    BROWSER_HEADLESS,
    COLLECTION_MODE,
    DESCRIPTION_COLLECTION,
    HH_RESUME_HASH,
    HUMANIZER_PROFILE,
    LOG_VERBOSE,
    MAX_PAGES,
    USE_COOKIES,
)
from parser.browser import ProfileType
from parser.collection_mode import CollectionMode
from parser.steps import (
    ApplicationErrorStrategy,
    ApplicationMode,
    DescriptionCollectionStrategy,
    Runner,
    RunOptions,
)
from parser.logger import Logger


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="HH.ru parser с автоматическими откликами")
    parser.add_argument(
        "--use-cookies",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Использовать сохранённые cookies (переопределяет USE_COOKIES из .env)",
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
        "--fail-fast",
        action="store_true",
        help="Остановить отклики при первой ошибке (не пропуск)",
    )
    parser.add_argument(
        "--continue-on-error",
        action="store_true",
        help="Продолжать отклики после ошибки (поведение по умолчанию)",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Меньше вывода в терминал (полный лог в logs/run_*.log)",
    )
    parser.add_argument(
        "--description",
        choices=[strategy.value for strategy in DescriptionCollectionStrategy],
        default=None,
        help="Описание вакансии: snippet (из выдачи) или full (со страницы вакансии)",
    )
    parser.add_argument(
        "--application-mode",
        choices=[mode.value for mode in ApplicationMode],
        default=None,
        help="Режим откликов при --click: http (быстро) или browser (Playwright). "
        "По умолчанию APPLICATION_MODE из .env",
    )
    parser.add_argument(
        "--recommendations",
        action="store_true",
        help="Сбор подборки вакансий под резюме (HH_RESUME_HASH в .env, пагинация по клику)",
    )
    return parser.parse_args()


def _resolve_collection_mode(args: argparse.Namespace) -> CollectionMode:
    if args.recommendations:
        return CollectionMode.RECOMMENDATIONS
    try:
        return CollectionMode(COLLECTION_MODE)
    except ValueError as exc:
        allowed = ", ".join(mode.value for mode in CollectionMode)
        raise SystemExit(
            f"Неверный COLLECTION_MODE={COLLECTION_MODE!r}. Допустимо: {allowed}"
        ) from exc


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

    if args.fail_fast:
        application_error_strategy = ApplicationErrorStrategy.FAIL_FAST
    else:
        application_error_strategy = ApplicationErrorStrategy.CONTINUE

    quiet = args.quiet or not LOG_VERBOSE

    if args.description is not None:
        description_collection = DescriptionCollectionStrategy(args.description)
    else:
        description_collection = DescriptionCollectionStrategy(DESCRIPTION_COLLECTION)

    if args.use_cookies is not None:
        use_cookies = args.use_cookies
    else:
        use_cookies = USE_COOKIES

    if args.application_mode is not None:
        application_mode = ApplicationMode(args.application_mode)
    else:
        application_mode = ApplicationMode(APPLICATION_MODE)

    collection_mode = _resolve_collection_mode(args)
    if collection_mode == CollectionMode.RECOMMENDATIONS and not HH_RESUME_HASH:
        raise SystemExit(
            "Для --recommendations или COLLECTION_MODE=recommendations "
            "нужен HH_RESUME_HASH в .env "
            "(хеш резюме из URL: ?resume=...&from=resumelist)"
        )

    options = RunOptions(
        max_pages=max_pages,
        headless=headless,
        profile=profile,
        use_cookies=use_cookies,
        do_clicks=args.click,
        application_mode=application_mode,
        application_error_strategy=application_error_strategy,
        description_collection=description_collection,
        collection_mode=collection_mode,
        quiet=quiet,
    )
    await Runner(options).run()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except RunError:
        sys.exit(1)
    except KeyboardInterrupt:
        Logger.warning("Прервано пользователем (Ctrl+C)")
        sys.exit(130)
    except Exception as e:
        Logger.error(f"Критическая ошибка: {e}")
        traceback.print_exc()
        sys.exit(1)
