# HH.ru Parser — автоматический парсер с откликами

Модульный парсер вакансий hh.ru с автоматическими откликами и анти-детектом.

## Возможности

- Авторизация через email/пароль или cookies из PostgreSQL
- Парсинг вакансий с поисковой выдачи
- Автоматические отклики (`--click` или из Django admin)
- Обработка модальных окон (подтверждение страны, сопроводительное, вопросы)
- Анти-детект: `PageHumanizer` с рандомными паузами и профилями `fast` / `normal` / `safe`
- Хранение в PostgreSQL (1 вакансия = 1 строка)
- Django admin (Unfold) для просмотра данных, фильтров и действий
- Фоновые действия админки через Celery (брокер — RabbitMQ)

---

## Что нужно заранее

| Сервис | Зачем |
|--------|--------|
| **Python 3.14** + venv `hh_hh` (pyenv) | парсер и admin |
| **PostgreSQL** | вакансии, cookies, настройки поиска |
| **RabbitMQ** | очередь задач Celery (только для фоновых actions в admin) |
| **Playwright Chromium** | парсер и браузерные отклики |

```bash
# Ubuntu: PostgreSQL и RabbitMQ
sudo apt install postgresql rabbitmq-server
sudo systemctl start postgresql rabbitmq-server
```

---

## Установка (один раз)

Из **корня проекта**:

```bash
source ~/.pyenv/activate   # если используете pyenv-скрипт из AGENTS.md
pyenv activate hh_hh

python -m pip install -r requirements.txt
playwright install chromium
```

Если `pypi.org` недоступен:

```bash
python -m pip install --timeout 120 -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt
```

Скопируйте и заполните конфиг:

```bash
cp .env.example .env
```

Минимум в `.env`: `HH_EMAIL`, `HH_PASSWORD`, `POSTGRES_*`. Остальное можно оставить как в `.env.example`.

Миграции БД (создают таблицы для парсера и admin):

```bash
cd admin
PYTHONPATH=".." python manage.py migrate
PYTHONPATH=".." python manage.py createsuperuser
cd ..
```

---

## Как запустить

### Парсер (CLI)

Из **корня проекта**, venv активирован:

```bash
python main.py --help

# Только сбор вакансий
python main.py

# С cookies из БД
python main.py --use-cookies

# Сбор + отклики после парсинга
python main.py --use-cookies --click

# Дополнительно
python main.py --max-pages 3 --profile fast --headless

# Подборка вакансий под резюме (пагинация по клику, search_session_id в URL)
# В .env: HH_RESUME_HASH=<хеш из ?resume=...>, опционально HH_BASE_URL=https://novosibirsk.hh.ru
# Вакансии привязываются к отдельной настройке «Подборка под резюме» в admin (не к активному поиску)
python main.py --use-cookies --recommendations --max-pages 3
```

Перед первым запуском с `--use-cookies` нужна авторизация (сохранит cookies в PostgreSQL):

```bash
python main.py
```

Параметры обычного поиска и сопроводительные письма — в admin: **Настройки поиска** (см. раздел ниже).

### Django admin

**Терминал 1** — веб-интерфейс:

```bash
pyenv activate hh_hh
cd admin
PYTHONPATH=".." python manage.py runserver
```

Откройте http://127.0.0.1:8000/admin/

**Терминал 2** (опционально) — фоновые действия «Откликнуться» и «Проверить состояние»:

```bash
pyenv activate hh_hh
cd admin
PYTHONPATH=".." celery -A admin_site worker -l info
```

Нужны запущенные **PostgreSQL** и **RabbitMQ**. В `.env`:

```env
CELERY_BROKER_URL=amqp://guest:guest@localhost:5672//
```

Если Celery worker **не** запущен, actions в admin выполняются **синхронно** (дольше, но работает без RabbitMQ).

После обновления кода **перезапустите Celery worker** — иначе он продолжит работать со старой версией в памяти.

Результаты фоновых задач:
- toast-уведомления в углу экрана (опрос раз в 10 с);
- таблица `django_celery_taskresult` в PostgreSQL;
- модель `AdminNotification` в БД.

### Отклики из admin

1. Валидные cookies в PostgreSQL (`python main.py` с логином хотя бы раз).
2. В списке вакансий выберите записи → действие **«Откликнуться»**.
3. По умолчанию `APPLICATION_MODE=http` — браузер не открывается, отклики через API hh.ru.
4. Вакансии с уже отправленным откликом пропускаются.

Проверка статуса отклика (приглашение / отказ): действие **«Проверить состояние»**.

---

## Флаги CLI

| Флаг | Описание |
|------|----------|
| (без флагов) | Парсинг вакансий |
| `--use-cookies` | Cookies из PostgreSQL |
| `--click` | Отклики после парсинга |
| `--continue-on-error` | При ошибке отклика продолжить остальные |
| `--max-pages N` | Страниц поиска |
| `--profile` | `fast` / `normal` / `safe` |
| `--headless` / `--no-headless` | Режим браузера |
| `--recommendations` | Подборка вакансий под резюме (см. ниже) |

---

## Два режима сбора вакансий

Парсер умеет собирать вакансии из **двух разных источников** на hh.ru. У каждого — своя настройка в admin, чтобы статистика и фильтры не путались.

### 1. Обычный поиск (`search`, по умолчанию)

```bash
python main.py --use-cookies
```

- URL строится из **активной** настройки поиска в admin: запрос, исключения, зарплата, опыт, поля.
- Собранные вакансии привязываются к этой активной настройке.
- Пагинация — переход по URL (`?page=0`, `?page=1`, …).
- Сопроводительное при `--click` — из активной настройки.

В admin: **Настройки поиска** → одна запись с галочкой **Активная** и источником **Поиск по запросу**.

### 2. Подборка под резюме (`recommendations`)

```bash
# в .env
HH_RESUME_HASH=02b3499eff0c2c1dda0039ed1f6d4c66423834
# опционально региональный домен:
# HH_BASE_URL=https://novosibirsk.hh.ru

python main.py --use-cookies --recommendations --max-pages 3
```

Или через `.env` без флага: `COLLECTION_MODE=recommendations`.

- URL: `?resume=<HH_RESUME_HASH>&from=resumelist` — хеш из ссылки «Подходящие вакансии» в личном кабинете hh.ru.
- Собранные вакансии привязываются к **отдельной** настройке **«Подборка под резюме»** (источник `recommendations`), **не** к активному поиску.
- Пагинация — **клик по кнопкам** внизу страницы (чтобы сохранился `search_session_id` в URL).
- Поля «Запрос», «Исключить» и т.д. у этой настройки на выдачу не влияют; важно **сопроводительное письмо** для откликов.

В admin: **Настройки поиска** → запись **Подборка под резюме** (создаётся миграцией). Её нельзя сделать активной — она только для режима `--recommendations`.

### Статистика и отклики

| Что | Обычный поиск | Подборка под резюме |
|-----|---------------|---------------------|
| Строка в статистике admin | Активная настройка | «Подборка под резюме» |
| Фильтр «Настройки поиска» | Своя настройка | Отдельная запись |
| Сопроводительное при отклике | Из привязанной настройки вакансии; если одна — её письмо, иначе — из активного поиска |

После добавления режима подборки выполните миграцию:

```bash
cd admin && PYTHONPATH=".." python manage.py migrate
```

---

## Конфигурация (`.env`)

Актуальный шаблон — в `.env.example`. Основное:

```env
HH_EMAIL=your_email@example.com
HH_PASSWORD=your_password

DJANGO_TIME_ZONE=Asia/Tomsk
CELERY_BROKER_URL=amqp://guest:guest@localhost:5672//

POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DATABASE=postgres
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres

MAX_PAGES=50
USE_COOKIES=true
# HH_BASE_URL=https://novosibirsk.hh.ru
# HH_RESUME_HASH=                # для --recommendations
# COLLECTION_MODE=search         # search | recommendations
APPLICATION_MODE=http          # http | browser
APPLICATION_HTTP_DELAY=1
DESCRIPTION_COLLECTION=snippet # snippet | full

BROWSER_HEADLESS=false
HUMANIZER_PROFILE=fast         # fast | normal | safe
```

При `--use-cookies` логин/пароль не обязательны, если cookies уже в БД.

Диапазоны пауз — `parser/browser/humanizer.py` (`DELAY_RANGES`).

---

## Тесты и типы

```bash
python -m pytest tests/ -v
python -m mypy parser main.py
```

---

## Архитектура

```
1hh_auto/
├── main.py                 # CLI парсера
├── parser/                 # логика парсера, БД, HTTP-отклики
├── logs/                   # HTML и HAR (runtime, не в git)
└── admin/                  # Django admin + Celery tasks
    ├── manage.py
    ├── admin_site/         # settings, celery app
    └── hhdata/             # модели, actions, миграции
```

### Прогон парсера

```
Runner.setup → Auth → GotoSearchPage → VacancyCollection → [Application если --click] → SummingUp
```

### Экраны после «Откликнуться» (браузер)

| Экран | Поведение |
|-------|-----------|
| `COUNTRY_CONFIRMATION` | Подтвердить страну |
| `COVER_LETTER_DIALOG` / `COVER_LETTER_PAGE` | Сопроводительное |
| `QUESTIONS_PAGE` | Пропуск, вакансия помечается «требуется действие» |
| `SIMPLE_RESPONSE` | Проверка успеха отклика |

---

## Данные

| Что | Где |
|-----|-----|
| HTML страниц | `logs/pages/` |
| HAR сессии | `logs/har/` |
| Вакансии, cookies, настройки | PostgreSQL |
| Результаты Celery | PostgreSQL (`django_celery_taskresult`) |

---

## Частые проблемы

| Симптом | Что проверить |
|---------|----------------|
| `ModuleNotFoundError: parser` при `manage.py` | Запускайте из `admin/` с `PYTHONPATH=".."` |
| Actions в admin «висят» | Запущен ли `celery -A admin_site worker` и RabbitMQ |
| `pip install` таймаут | Зеркало: `-i https://pypi.tuna.tsinghua.edu.cn/simple` |
| Отклики не идут | Cookies в БД, `APPLICATION_MODE`, лимит HH (~200 откликов/сутки) |
| Таблицы не найдены | `cd admin && PYTHONPATH=".." python manage.py migrate` |
| `ImportError` при `runserver` (circular import) | Перезапустите `runserver` после обновления кода; `database.py` не должен импортировать `parser.steps` |

---

## Важно

- Используйте на свой риск
- Соблюдайте правила hh.ru
- Проверяйте результаты парсинга перед массовыми откликами
- Не запускайте слишком часто
