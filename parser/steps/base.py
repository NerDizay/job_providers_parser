"""Базовый класс шага прогона"""

from parser.steps.context import RunContext


class Step:
    """Один шаг прогона."""

    def __init__(self, ctx: RunContext) -> None:
        self.ctx = ctx

    async def run(self) -> None:
        raise NotImplementedError
