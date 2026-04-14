# Конфигурация проекта

В этом документе описаны все конфигурационные файлы и переменные окружения проекта VisGen.

## Обзор

Проект использует модульную систему конфигурации на основе Pydantic Settings. Все настройки разделены по функциональным областям и находятся в директории `src/infrastructure/config/`. Каждый файл содержит класс настроек с префиксами переменных окружения и значениями по умолчанию.

## Структура конфигурационных файлов

### 1. База данных (`database.py`)

**Файл:** `src/infrastructure/config/database.py`

Настройки подключения к PostgreSQL базе данных.

| Параметр | Тип | Значение по умолчанию | Описание |
|----------|-----|----------------------|----------|
| `host` | `str` | `"localhost"` | Хост базы данных |
| `port` | `int` | `5432` | Порт базы данных |
| `name` | `str` | `"vis_gen"` | Имя базы данных |
| `user` | `str` | `"postgres"` | Имя пользователя |
| `password` | `str` | `"postgres"` | Пароль пользователя |
| `pool_size` | `int` | `20` | Размер пула соединений |
| `max_overflow` | `int` | `10` | Максимальное количество соединений сверх пула |
| `echo` | `bool` | `False` | Логирование SQL-запросов |

**Свойства:**
- `url` - URL для асинхронного подключения (postgresql+asyncpg://...)
- `sync_url` - URL для синхронного подключения

**Переменные окружения:** Все параметры имеют префикс `DB_` (например, `DB_HOST`, `DB_PORT`).

### 2. Аутентификация (`auth.py`)

**Файл:** `src/infrastructure/config/auth.py`

Настройки аутентификации и авторизации.

| Параметр | Тип | Значение по умолчанию | Описание |
|----------|-----|----------------------|----------|
| `api_key_header` | `str` | `"X-API-Key"` | HTTP-заголовок для передачи API-ключа |
| `api_key_length` | `int` | `32` | Длина генерируемого API-ключа |
| `token_expire_minutes` | `int` | `60` | Время жизни токена в минутах |

**Переменные окружения:** Префикс `AUTH_` (например, `AUTH_API_KEY_HEADER`).

### 3. Внешние API (`external.py`)

**Файл:** `src/infrastructure/config/external.py`

Настройки для интеграции с внешними сервисами (Fal.ai, платежные вебхуки).

| Параметр | Тип | Значение по умолчанию | Описание |
|----------|-----|----------------------|----------|
| `fal_api_key` | `str` | `"7a7e6470-91c9-47dc-b213-04848d6489b2:657d5841327b2dc2f77e5c4c43d51395"` | API-ключ Fal.ai |
| `fal_api_url` | `str` | `"https://api.fal.ai"` | Базовый URL API Fal.ai |
| `fal_timeout` | `int` | `30` | Таймаут запросов в секундах |
| `fal_max_retries` | `int` | `3` | Максимальное количество повторных попыток |
| `payment_webhook_url` | `str` | `""` | URL для отправки платежных вебхуков |
| `payment_webhook_secret` | `str` | `""` | Секрет для подписи вебхуков |
| `providers` | `List[str]` | `["fal.ai", "fal.ai.backup"]` | Список провайдеров для фейловера |
| `provider_switch_threshold` | `int` | `5` | Количество ошибок перед переключением провайдера |
| `provider_switch_cooldown` | `int` | `300` | Время охлаждения перед возвратом к основному провайдеру (секунды) |

**Переменные окружения:** Префикс `EXTERNAL_` (например, `EXTERNAL_FAL_API_KEY`).

### 4. Логирование (`logging.py`)

**Файл:** `src/infrastructure/config/logging.py`

Настройки системы логирования.

| Параметр | Тип | Значение по умолчанию | Описание |
|----------|-----|----------------------|----------|
| `level` | `str` | `"INFO"` | Уровень логирования (DEBUG, INFO, WARNING, ERROR, CRITICAL) |
| `json_format` | `bool` | `False` | Использовать JSON-формат для логов |
| `log_dir` | `str` | `"logs"` | Директория для хранения лог-файлов |
| `max_file_size` | `int` | `100 * 1024 * 1024` | Максимальный размер лог-файла (100 МБ) |
| `backup_count` | `int` | `7` | Количество хранимых архивных файлов |
| `rotation` | `str` | `"midnight"` | Стратегия ротации ("midnight" или "size") |
| `console_enabled` | `bool` | `True` | Включить вывод в консоль |
| `console_format` | `str` | `"%(asctime)s - %(name)s - %(levelname)s - %(message)s"` | Формат консольного вывода |
| `sqlalchemy_level` | `str` | `"WARNING"` | Уровень логирования SQLAlchemy |
| `httpx_level` | `str` | `"WARNING"` | Уровень логирования HTTPX |
| `uvicorn_level` | `str` | `"INFO"` | Уровень логирования Uvicorn |

**Функции:**
- `setup_logging()` - настраивает логирование при запуске приложения
- `get_logger(name)` - возвращает именованный логгер

**Переменные окружения:** Префикс `LOGGING_` (например, `LOGGING_LEVEL`).

### 5. Метрики (`metrics.py`)

**Файл:** `src/infrastructure/config/metrics.py`

Настройки сбора метрик Prometheus.

| Параметр | Тип | Значение по умолчанию | Описание |
|----------|-----|----------------------|----------|
| `enabled` | `bool` | `True` | Включить сбор метрик |
| `port` | `int` | `9090` | Порт для эндпоинта метрик |
| `path` | `str` | `"/metrics"` | Путь к эндпоинту метрик |
| `namespace` | `str` | `"vis_gen"` | Пространство имен для метрик |
| `subsystem` | `str` | `"api"` | Подсистема для метрик |

**Переменные окружения:** Префикс `METRICS_` (например, `METRICS_ENABLED`).

### 6. Ограничение запросов (`rate_limit.py`)

**Файл:** `src/infrastructure/config/rate_limit.py`

Настройки rate limiting (ограничения частоты запросов).

| Параметр | Тип | Значение по умолчанию | Описание |
|----------|-----|----------------------|----------|
| `rate_limit` | `str` | `"10/minute"` | Лимит запросов (формат: "число/единица") |
| `block_duration` | `int` | `60` | Длительность блокировки в секундах |
| `storage_url` | `str` | `"memory://"` | URL хранилища (memory:// для памяти, redis:// для Redis) |
| `exempt_paths` | `list` | `["/health", "/metrics", "/docs", "/openapi.json"]` | Пути, исключенные из ограничений |

**Переменные окружения:** Префикс `RATE_LIMIT_` (например, `RATE_LIMIT_RATE_LIMIT`).

## Переменные окружения

Все настройки могут быть переопределены через переменные окружения. Полный список переменных приведен в файле `.env.example`.

### Быстрый старт

1. Скопируйте файл `.env.example` в `.env`:
   ```bash
   cp .env.example .env
   ```

2. Отредактируйте `.env` файл, установив нужные значения:
   ```bash
   # База данных
   DB_HOST=localhost
   DB_PORT=5432
   DB_NAME=vis_gen
   DB_USER=postgres
   DB_PASSWORD=your_password
   
   # Fal.ai API
   EXTERNAL_FAL_API_KEY=your_fal_api_key
   
   # Режим приложения
   APP_MODE=api  # или "worker" для фонового воркера
   ```

3. Запустите приложение:
   ```bash
   python -m src.main
   ```

### Полный список переменных окружения

```env
# Database configuration
DB_HOST=localhost
DB_PORT=5432
DB_NAME=vis_gen
DB_USER=postgres
DB_PASSWORD=postgres
DB_POOL_SIZE=20
DB_MAX_OVERFLOW=10
DB_ECHO=false

# Redis configuration
REDIS_URL=redis://localhost:6379/0

# Fal.ai API configuration
EXTERNAL_FAL_API_KEY=7a7e6470-91c9-47dc-b213-04848d6489b2:657d5841327b2dc2f77e5c4c43d51395
EXTERNAL_FAL_API_URL=https://api.fal.ai
EXTERNAL_FAL_TIMEOUT=30
EXTERNAL_FAL_MAX_RETRIES=3

# Authentication
AUTH_API_KEY_HEADER=X-API-Key
AUTH_API_KEY_LENGTH=32
AUTH_TOKEN_EXPIRE_MINUTES=60

# Rate limiting
RATE_LIMIT_RATE_LIMIT=10/minute
RATE_LIMIT_BLOCK_DURATION=60
RATE_LIMIT_STORAGE_URL=memory://
RATE_LIMIT_EXEMPT_PATHS=/health,/metrics,/docs,/openapi.json,/favicon.ico,/redoc,/

# Logging
LOGGING_LEVEL=INFO
LOGGING_JSON_FORMAT=false
LOGGING_LOG_DIR=logs
LOGGING_MAX_FILE_SIZE=104857600  # 100MB
LOGGING_BACKUP_COUNT=7
LOGGING_ROTATION=midnight
LOGGING_CONSOLE_ENABLED=true
LOGGING_CONSOLE_FORMAT=%(asctime)s - %(name)s - %(levelname)s - %(message)s
LOGGING_SQLALCHEMY_LEVEL=WARNING
LOGGING_HTTPX_LEVEL=WARNING
LOGGING_UVICORN_LEVEL=INFO

# Metrics
METRICS_ENABLED=true
METRICS_PORT=9090
METRICS_PATH=/metrics
METRICS_NAMESPACE=vis_gen
METRICS_SUBSYSTEM=api

# External API
EXTERNAL_PAYMENT_WEBHOOK_URL=https://example.com/webhook
EXTERNAL_PAYMENT_WEBHOOK_SECRET=your_webhook_secret
EXTERNAL_PROVIDERS=fal.ai,fal.ai.backup
EXTERNAL_PROVIDER_SWITCH_THRESHOLD=5
EXTERNAL_PROVIDER_SWITCH_COOLDOWN=300

# Application mode
APP_MODE=api  # или "worker" для background worker

# Testing (optional, used by pytest)
TESTING=false
```

## Конфигурация для разных окружений

### Разработка (Development)
- Используйте значения по умолчанию
- База данных: локальный PostgreSQL
- Redis: не требуется (используется memory storage)
- Логирование: в консоль и файлы

### Тестирование (Testing)
- Установите `TESTING=true`
- База данных: тестовая (используется отдельная схема)
- Rate limiting: отключен или увеличен лимит
- Метрики: могут быть отключены

### Продакшен (Production)
- Обязательно установите секретные ключи:
  - `EXTERNAL_FAL_API_KEY` - ваш реальный ключ Fal.ai
  - `EXTERNAL_PAYMENT_WEBHOOK_SECRET` - секрет для вебхуков
  - `DB_PASSWORD` - надежный пароль базы данных
- Используйте Redis для rate limiting: `RATE_LIMIT_STORAGE_URL=redis://redis:6379/0`
- Включите JSON-логирование: `LOGGING_JSON_FORMAT=true`
- Настройте мониторинг метрик

## Примечания

1. **Приоритет настроек:** Переменные окружения имеют наивысший приоритет, затем значения из файла `.env`, затем значения по умолчанию.

2. **Безопасность:** Никогда не коммитьте файлы `.env` с реальными секретами в репозиторий. Используйте `.env.example` как шаблон.

3. **Docker:** При использовании Docker Compose настройки передаются через environment variables в `docker-compose.yml`.

4. **Миграции:** Для Alembic миграций используется отдельный конфиг `alembic.ini`, который наследует настройки базы данных из переменных окружения.

## Ссылки

- [Документация Pydantic Settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/)
- [Документация FastAPI Configuration](https://fastapi.tiangolo.com/advanced/settings/)
- [Документация Prometheus](https://prometheus.io/docs/introduction/overview/)