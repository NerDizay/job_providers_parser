from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from hhdata.db_backup import run_pg_dump


class Command(BaseCommand):
    help = "Создаёт сжатый дамп PostgreSQL (pg_dump -Fc)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--output",
            type=str,
            default="",
            help="Путь к файлу дампа (.dump). По умолчанию: data/backups/hh_auto_YYYYMMDD_HHMMSS.dump",
        )

    def handle(self, *args, **options):
        if options["output"]:
            output_path = Path(options["output"]).expanduser().resolve()
        else:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = (
                Path(settings.ROOT_DIR)
                / "data"
                / "backups"
                / f"hh_auto_{timestamp}.dump"
            )

        try:
            run_pg_dump(output_path)
        except FileNotFoundError as exc:
            raise CommandError("pg_dump не найден — установите PostgreSQL client") from exc
        except Exception as exc:
            raise CommandError(f"Не удалось создать дамп: {exc}") from exc

        self.stdout.write(self.style.SUCCESS(f"Дамп сохранён: {output_path}"))
