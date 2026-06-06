"""Шаг: итоговый отчёт"""

from parser.logger import Logger
from parser.steps.base import Step


class SummingUpStep(Step):
    async def run(self) -> None:
        lines = [
            (
                f"Найдено: {self.ctx.vacancies_count:,}, "
                f"обработано: {self.ctx.collected_count:,}, "
                f"новых: {self.ctx.new_count:,}"
            ),
        ]
        if self.ctx.applications_total:
            lines.append(
                f"Отклики: {self.ctx.applications_ok} ok, "
                f"{self.ctx.applications_failed} ошибок, "
                f"{self.ctx.applications_skipped} пропущено "
                f"из {self.ctx.applications_total}"
            )
        Logger.milestone(" | ".join(lines))
