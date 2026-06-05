"""Точка входа в приложение hh.ru parser"""

# python main.py  запуск с авторизацией без кликов
# python main.py --use-cookies --click  запуск когда куки уже есть
import asyncio
import sys
from orchestrator import ScenarioOrchestrator


async def main():
    """Запуск парсера hh.ru"""
    orchestrator = ScenarioOrchestrator()
    await orchestrator.run_scenario_1(
        use_cookies='--use-cookies' in sys.argv,
        do_clicks='--click' in sys.argv
    )


if __name__ == '__main__':
    asyncio.run(main())
