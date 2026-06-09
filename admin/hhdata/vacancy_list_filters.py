"""Порядок и подписи фильтров changelist вакансий.

Чтобы изменить порядок — отредактируйте VACANCY_LIST_FILTER_ORDER.
Подписи в панели фильтров — в VACANCY_LIST_FILTER_LABELS.
"""

VACANCY_LIST_FILTER_ORDER = (
    "search_config",
    "has_responded",
    "employer_response",
    "job_provider",
    "created_at",
    "blacklist",
    "dead",
)

VACANCY_LIST_FILTER_LABELS = {
    "search_config": "Настройки поиска",
    "has_responded": "Отклик",
    "employer_response": "Обратная связь",
    "job_provider": "Job-провайдер",
    "created_at": "Период",
    "blacklist": "Чёрный список",
    "dead": "Недоступность",
}
