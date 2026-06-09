"""Тесты слоя PostgreSQL"""

import inspect

from parser.database import Database
from parser.steps.context import DescriptionCollectionStrategy


def test_save_vacancy_upsert_does_not_overwrite_responded() -> None:
    source = inspect.getsource(Database.save_vacancy)
    assert "responded = EXCLUDED.responded" not in source
    assert "responded_at = EXCLUDED.responded_at" not in source
    assert "dead = EXCLUDED.dead" not in source
    assert "required_action = EXCLUDED.required_action" not in source
    assert "FALSE" in source
    assert "RequiredAction.NONE" in source


def test_description_collection_strategy_values() -> None:
    assert DescriptionCollectionStrategy.SNIPPET.value == "snippet"
    assert DescriptionCollectionStrategy.FULL.value == "full"
