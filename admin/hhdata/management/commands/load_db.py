from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from hhdata.db_backup import database_has_data, run_pg_restore


class Command(BaseCommand):
    help = "Загружает дамп PostgreSQL (pg_restore)."

    def add_arguments(self, parser):
        parser.add_argument(
            "dump_path",
            type=str,
            help="Путь к файлу дампа (.dump)",
        )
        parser.add_argument(
            "--yes",
            action="store_true",
            help="Не спрашивать подтверждение, если БД не пустая",
        )

    def handle(self, *args, **options):
        dump_path = Path(options["dump_path"]).expanduser().resolve()
        if not dump_path.exists():
            raise CommandError(f"Файл не найден: {dump_path}")

        if database_has_data() and not options["yes"]:
            self.stdout.write(
                self.style.WARNING(
                    "База данных не пустая. Текущие данные будут перезаписаны."
                )
            )
            answer = input("Продолжить? [y/N]: ").strip().lower()
            if answer != "y":
                self.stdout.write("Отменено.")
                return

        try:
            run_pg_restore(dump_path)
        except FileNotFoundError as exc:
            raise CommandError("pg_restore не найден — установите PostgreSQL client") from exc
        except Exception as exc:
            raise CommandError(f"Не удалось загрузить дамп: {exc}") from exc

        self.stdout.write(self.style.SUCCESS(f"Дамп загружен: {dump_path}"))
