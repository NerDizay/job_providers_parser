"""Шаг: итоговый отчёт"""

from parser.logger import Logger
from parser.steps.base import Step


class SummingUpStep(Step):
    async def run(self) -> None:
        lines = [
            f"Найдено: {self.ctx.vacancies_count:,}, собрано: {self.ctx.collected_count:,}",
        ]
        if self.ctx.applications_total:
            lines.append(
                f"Отклики: {self.ctx.applications_ok} ok, "
                f"{self.ctx.applications_failed} ошибок "
                f"из {self.ctx.applications_total}"
            )
        Logger.milestone(" | ".join(lines))
