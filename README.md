# HH.ru Parser - Автоматический парсер с откликами

Модульный парсер вакансий hh.ru с автоматическими откликами и анти-детектом.

## ✨ Возможности

- ✅ Авторизация через email/пароль или cookies
- ✅ Парсинг вакансий с поисковой выдачи
- ✅ Автоматические отклики на вакансии (--click)
- ✅ Обработка модальных окон (подтверждение страны, сопроводительное)
- ✅ Анти-детект: рандомные задержки 5-15 сек, движения мыши
- ✅ Дедупликация вакансий через Redis
- ✅ Сохранение данных в JSON

## 🚀 Быстрый старт

### 1. Установка

```bash
pip install -r requirements.txt
playwright install chromium
```

### 2. Настройка .env

```bash
# Файл уже создан, проверьте настройки
cat .env
```

### 3. Запуск Redis

```bash
docker run -d -p 6379:6379 -e REDIS_PASSWORD=redis_2026 redis:7-alpine redis-server --requirepass redis_2026
```

### 4. Запуск парсера

```bash
# Только парсинг вакансий
python main.py

# Парсинг + автоматические отклики
python main.py --use-cookies --click
```

## 📋 Флаги запуска

| Флаг | Описание |
|------|----------|
| (без флагов) | Парсинг вакансий (1 страница) |
| `--use-cookies` | Использовать сохранённые cookies |
| `--click` | Автоматические отклики после парсинга |

## ⚙️ Конфигурация

### .env файл

```env
# Авторизация hh.ru
HH_EMAIL=your_email@example.com
HH_PASSWORD=your_password

# Redis
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_PASSWORD=redis_2026
REDIS_DEFAULT_TTL=3600

# Парсинг
MAX_PAGES=1
MIN_RESPONSE_DELAY=5000
MAX_RESPONSE_DELAY=15000

# Браузер
BROWSER_HEADLESS=false
```

### search_config.json

Настройки поиска: ключевые слова, фильтры, параметры URL.

## 🏗 Архитектура проекта

```
1hh_auto/
├── main.py                  # Точка входа (18 строк!)
├── orchestrator.py          # Оркестратор сценариев
├── actions/                 # Действия
│   ├── auth.py              # Авторизация
│   ├── search.py            # Поиск вакансий
│   ├── vacancy_collector.py # Сбор вакансий
│   └── response_action.py   # Автоматические отклики
├── core/                    # Базовая логика
│   ├── browser.py           # Playwright менеджер
│   ├── redis_client.py      # Redis клиент
│   └── dialog_handler.py    # Обработка диалогов
├── config/                  # Конфигурация
│   └── settings.py          # ConfigManager
├── schemas/                 # Pydantic модели
├── utils/                   # Утилиты
└── data/                    # Сохранённые данные
```

## 📊 Данные

### Сохранение

- **Redis**: данные вакансий (TTL: 1 час)
- **JSON**: `data/vacancies.json`

### Redis ключи

- `vacancies:ids` - множество всех ID вакансий
- `vacancy:{id}` - данные конкретной вакансии
- `error:{id}` - ошибки откликов

## 🛠 Утилиты

### Очистка Redis

```bash
python clear_redis.py
```

## ⚠️ Важно

- Используйте на свой риск
- Соблюдайте правила hh.ru
- Проверяйте результаты парсинга перед запуском откликов
- Не запускайте слишком часто

## 📝 Статус

✅ Сценарий 1: Полный цикл парсинга - **ГОТОВ**
✅ Сценарий 2: Автоматические отклики - **ГОТОВ**
