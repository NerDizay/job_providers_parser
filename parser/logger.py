"""Логирование: терминал, файл прогона, декоратор"""

import functools
import inspect
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Optional, TextIO, TypeVar, Union

from parser.log_retention import reserve_slot

LogMessage = Union[str, Callable[..., Optional[str]]]

MAX_RUN_LOG_FILES = 3

F = TypeVar("F", bound=Callable[..., Any])


class LogLevel(str, Enum):
    DEBUG = "debug"
    INFO = "info"
    SUCCESS = "success"
    WARNING = "warning"
    ERROR = "error"


class LogWhen(str, Enum):
    BEFORE = "before"
    AFTER = "after"
    ERROR = "error"


class Logger:
    """Вывод в терминал (с цветами) и в файл прогона (plain text)."""

    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    RESET = "\033[0m"

    _quiet: bool = False
    _log_path: Optional[Path] = None
    _file: Optional[TextIO] = None
    _PRINT: dict[LogLevel, Callable[[str], None]] = {}

    @classmethod
    def configure(cls, *, quiet: bool = False, logs_dir: Path) -> Path:
        """Открывает logs/run_YYYYMMDD_HHMMSS.log. Вызывается один раз за прогон."""
        cls.close()
        cls._quiet = quiet
        logs_dir.mkdir(parents=True, exist_ok=True)
        reserve_slot(logs_dir, "run_*.log", MAX_RUN_LOG_FILES)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        cls._log_path = logs_dir / f"run_{timestamp}.log"
        cls._file = cls._log_path.open("a", encoding="utf-8")
        cls._write_file(f"=== Run started {datetime.now().isoformat()} quiet={quiet} ===")
        return cls._log_path

    @classmethod
    def close(cls) -> None:
        if cls._file is not None:
            cls._file.close()
            cls._file = None

    @classmethod
    def _get_print(cls, level: LogLevel) -> Callable[[str], None]:
        if not cls._PRINT:
            cls._PRINT = {
                LogLevel.DEBUG: cls._print_debug,
                LogLevel.INFO: cls._print_info,
                LogLevel.SUCCESS: cls._print_success,
                LogLevel.WARNING: cls._print_warning,
                LogLevel.ERROR: cls._print_error,
            }
        return cls._PRINT[level]

    @staticmethod
    def _print_debug(message: str) -> None:
        print(message)

    @staticmethod
    def _print_info(message: str) -> None:
        print(f"{Logger.BLUE}ℹ️ {message}{Logger.RESET}")

    @staticmethod
    def _print_success(message: str) -> None:
        print(f"{Logger.GREEN}✅ {message}{Logger.RESET}")

    @staticmethod
    def _print_warning(message: str) -> None:
        print(f"{Logger.YELLOW}⚠️ {message}{Logger.RESET}")

    @staticmethod
    def _print_error(message: str) -> None:
        print(f"{Logger.RED}❌ {message}{Logger.RESET}")

    @classmethod
    def _write_file(cls, line: str) -> None:
        if cls._file is not None:
            cls._file.write(line + "\n")
            cls._file.flush()

    @classmethod
    def _console_visible(cls, level: LogLevel) -> bool:
        if level == LogLevel.DEBUG:
            return False
        if cls._quiet:
            return level in (LogLevel.WARNING, LogLevel.ERROR, LogLevel.SUCCESS)
        return True

    @classmethod
    def write(
        cls,
        level: LogLevel,
        message: str,
        *,
        force_console: bool = False,
    ) -> None:
        timestamp = datetime.now().strftime("%H:%M:%S")
        cls._write_file(f"[{timestamp}] [{level.value.upper()}] {message}")
        if force_console or cls._console_visible(level):
            cls._get_print(level)(message)

    @classmethod
    def milestone(cls, message: str) -> None:
        """Важное сообщение — всегда в терминале и в файле."""
        cls.write(LogLevel.INFO, message, force_console=True)

    @staticmethod
    def debug(message: str) -> None:
        Logger.write(LogLevel.DEBUG, message)

    @staticmethod
    def success(message: str) -> None:
        Logger.write(LogLevel.SUCCESS, message)

    @staticmethod
    def warning(message: str) -> None:
        Logger.write(LogLevel.WARNING, message)

    @staticmethod
    def error(message: str) -> None:
        Logger.write(LogLevel.ERROR, message)

    @staticmethod
    def info(message: str) -> None:
        Logger.write(LogLevel.INFO, message)


def _invoke_kwargs(message: LogMessage, kwargs: dict[str, Any]) -> Optional[str]:
    if isinstance(message, str):
        return message
    try:
        return message(**kwargs)
    except TypeError:
        return message()


class Log:
    """Декоратор логирования для методов и функций."""

    def __call__(
        self,
        level: LogLevel,
        message: LogMessage,
        *,
        when: LogWhen = LogWhen.BEFORE,
    ) -> Callable[[F], F]:
        def decorator(func: F) -> F:
            signature = inspect.signature(func)

            def _write(bound: inspect.BoundArguments, **extra: Any) -> None:
                kwargs = dict(bound.arguments)
                kwargs.update(extra)
                text = _invoke_kwargs(message, kwargs)
                if text:
                    Logger.write(level, text)

            if inspect.iscoroutinefunction(func):

                @functools.wraps(func)
                async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                    bound = signature.bind_partial(*args, **kwargs)
                    bound.apply_defaults()

                    if when == LogWhen.BEFORE:
                        _write(bound)

                    try:
                        result = await func(*args, **kwargs)
                    except Exception as exc:
                        if when == LogWhen.ERROR:
                            _write(bound, error=exc)
                        raise

                    if when == LogWhen.AFTER:
                        _write(bound, result=result)

                    return result

                return async_wrapper  # type: ignore[return-value]

            @functools.wraps(func)
            def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
                bound = signature.bind_partial(*args, **kwargs)
                bound.apply_defaults()

                if when == LogWhen.BEFORE:
                    _write(bound)

                try:
                    result = func(*args, **kwargs)
                except Exception as exc:
                    if when == LogWhen.ERROR:
                        _write(bound, error=exc)
                    raise

                if when == LogWhen.AFTER:
                    _write(bound, result=result)

                return result

            return sync_wrapper  # type: ignore[return-value]

        return decorator


log = Log()
