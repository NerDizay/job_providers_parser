"""Шаги и оркестратор прогона парсера hh.ru"""

from parser.steps.step_auth import AuthStep
from parser.steps.base import Step
from parser.collection_mode import CollectionMode
from parser.steps.context import (
    RunContext,
    RunOptions,
    ApplicationErrorStrategy,
    DescriptionCollectionStrategy,
    ApplicationMode,
)
from parser.steps.step_goto_search_page import GotoSearchPageStep
from parser.steps.step_application import ApplicationForPositionStep
from parser.steps.runner import Runner
from parser.steps.step_summing_up import SummingUpStep
from parser.steps.step_vacancy_collection import VacancyCollectionStep

__all__ = [
    "Runner",
    "RunOptions",
    "RunContext",
    "ApplicationErrorStrategy",
    "ApplicationMode",
    "CollectionMode",
    "DescriptionCollectionStrategy",
    "Step",
    "AuthStep",
    "GotoSearchPageStep",
    "VacancyCollectionStep",
    "ApplicationForPositionStep",
    "SummingUpStep",
]
