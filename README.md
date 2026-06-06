# HH.ru Parser — автоматический парсер с откликами

Модульный парсер вакансий hh.ru с автоматическими откликами и анти-детектом.

## Возможности

- Авторизация через email/пароль или cookies из PostgreSQL
- Парсинг вакансий с поисковой выдачи
- Автоматические отклики (`--click`)
- Обработка модальных окон (подтверждение страны, сопроводительное, вопросы)
- Анти-детект: `PageHumanizer` с рандомными паузами и профилями `fast` / `normal` / `safe`
- Хранение в PostgreSQL (1 вакансия = 1 строка)
- Сохранение HTML-страниц и HAR-сессий в `logs/`
- Django admin для просмотра данных

## Быстрый старт

### 1. Окружение

```bash
source ~/.pyenv/activate # Только для Кости, обычно достаточно установить pyenv и следовать инструкциям в терминале, чтобы pyenv был доступен в любом терминале
pyenv activate hh_hh
python -m pip install -r requirements.txt
playwright install chromium
```

### 2. Настройка `.env`

```bash
cp .env.example .env
# заполните HH_EMAIL, HH_PASSWORD и параметры PostgreSQL
```

### 3. PostgreSQL и миграции

Таблицы `vacancies`, `cookies`, `collection_stats` создаются Django-миграциями (см. раздел **Django admin**). Перед первым запуском парсера выполните `migrate` в `admin/`.

### 4. Запуск

```bash
python main.py --help

# Только парсинг
python main.py

# С cookies + отклики
python main.py --use-cookies --click

# Дополнительные опции
python main.py --max-pages 3 --profile safe --headless
```

### 5. Тесты и типы

```bash
python -m pytest tests/ -v
python -m mypy parser main.py
```

## Флаги запуска

| Флаг | Описание |
|------|----------|
| (без флагов) | Парсинг вакансий |
| `--use-cookies` | Использовать cookies из PostgreSQL |
| `--click` | Автоматические отклики после парсинга |
| `--continue-on-error` | При ошибке отклика продолжить остальные (по умолчанию — стоп на первой) |
| `--max-pages N` | Страниц поиска (переопределяет `.env`) |
| `--profile` | `fast` / `normal` / `safe` |
| `--headless` / `--no-headless` | Режим браузера |

## Конфигурация

Параметры в `.env`:

```env
HH_EMAIL=your_email@example.com
HH_PASSWORD=your_password

POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DATABASE=postgres
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres

MAX_PAGES=1
BROWSER_HEADLESS=false
HUMANIZER_PROFILE=safe
```

Параметры поиска и сопроводительное письмо — в админке (**HH.ru → Настройки поиска**).

Диапазоны пауз — в `parser/browser/humanizer.py` (`DELAY_RANGES`).

При `--use-cookies` логин/пароль не обязательны, если cookies уже сохранены в PostgreSQL.

## Архитектура

```
1hh_auto/
├── main.py                      # Точка входа, CLI
├── parser/
│   ├── settings.py              # .env, URL поиска
│   ├── database.py              # PostgreSQL
│   ├── dto.py                   # Vacancy dataclass
│   ├── logger.py
│   ├── errors.py
│   ├── browser/
│   │   ├── browser.py           # Playwright + HAR
│   │   ├── humanizer.py         # Паузы, human-like действия, save_page
│   │   ├── captcha.py
│   │   ├── selectors.py         # Page Object Model
│   │   └── application.py       # ApplicationDialogs после «Откликнуться»
│   └── steps/
│       ├── runner.py            # Runner — setup, registry, cleanup
│       ├── context.py           # RunOptions, RunContext
│       ├── base.py              # Step
│       ├── step_auth.py
│       ├── step_goto_search_page.py
│       ├── step_vacancy_collection.py
│       ├── step_application.py
│       └── step_summing_up.py
├── logs/                        # runtime: pages/, har/ (содержимое не в git)
└── admin/                       # Django Unfold admin
```

### Прогон

```
Runner.setup → Auth → GotoSearchPage → VacancyCollection → [Application если --click] → SummingUp
```

Новый шаг — класс `Step` + одна строка в `Runner._build_steps()`.

### PageHumanizer

- `wait(DelayType, page)` — пауза по типу из `DELAY_RANGES`
- `human_click`, `human_fill` — действия с паузами
- `navigate` — goto / back / click + сохранение HTML
- профили `fast` (×0.5), `normal` (×1.0), `safe` (×1.5)

## Обработка экранов после «Откликнуться»

Логика в `parser/browser/application.py` (`ApplicationDialogs`, `ApplicationScreen`).

| Экран | Поведение |
|-------|-----------|
| `COUNTRY_CONFIRMATION` | Подтвердить страну → рекурсивно следующий экран |
| `COVER_LETTER_DIALOG` | Заполнить сопроводительное в popup |
| `COVER_LETTER_PAGE` | Заполнить сопроводительное на странице |
| `QUESTIONS_PAGE` | Пропуск (нужен ручной ответ) |
| `SIMPLE_RESPONSE` | Проверка успеха: текст «Вы откликнулись» / «Отклик отправлен» или скрыта кнопка отклика |

Приоритет определения: страна → popup с письмом → вопросы → страница с письмом → простой отклик.

## Данные

| Что | Где |
|-----|-----|
| HTML страниц | `logs/pages/{timestamp}_{name}.html` |
| HAR сессии | `logs/har/session_{timestamp}.har` |
| Вакансии, cookies, stats | PostgreSQL |

### Django admin

Admin и парсер используют одну PostgreSQL. Таблицы данных создаются миграциями приложения `hhdata` (включая singleton-запись **Настройки поиска**).

**Первый запуск** — из корня проекта, с активированным venv:

```bash
cd admin
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Если таблицы уже были созданы вручную или старой версией парсера, один раз:

```bash
python manage.py migrate hhdata --fake-initial
```

После этого откройте http://127.0.0.1:8000/admin/ и войдите под созданным суперпользователем.

Нужен `.env` в корне проекта — Django admin читает оттуда `POSTGRES_*` (как и парсер).

**Отклик из админки:** в списке вакансий выберите одну или несколько → действие «Откликнуться». Откроется браузер (не headless), cookies берутся из PostgreSQL. Вакансии с `responded=responded` пропускаются. Перед первым откликом нужны валидные cookies (авторизация через `python main.py`).

## Важно

- Используйте на свой риск
- Соблюдайте правила hh.ru
- Проверяйте результаты парсинга перед запуском откликов
- Не запускайте слишком часто
