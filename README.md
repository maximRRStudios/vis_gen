# VisGen - Микросервис для генерации контента

Микросервис для генерации изображений и видео с использованием Fal.ai API, включающий систему пользователей с балансом, вебхуки для пополнения баланса, rate limiting, метрики и логирование.

## Функциональные возможности

- **Генерация изображений**: по промпту или по изображению + промпту
- **Генерация видео**: из текста или из изображения + промпту
- **Управление пользователей**: регистрация, аутентификация по API ключу
- **Балансовая система**: пополнение через вебхуки, списание за генерацию
- **Асинхронная обработка**: задачи генерации не блокируют API
- **Улучшенные retry механизмы**: автоматические повторные попытки с экспоненциальным backoff, джиттером и circuit breaker
- **Dead letter queue**: хранение неудачных задач после исчерпания попыток для последующего анализа
- **Кастомные исключения**: структурированная иерархия исключений для точной диагностики ошибок
- **Rate limiting**: 10 запросов в минуту, блокировка на 60 сек при превышении
- **Метрики Prometheus**: сбор расширенных метрик (количество генераций, ошибки, себестоимость, вебхуки, переключения провайдеров)
- **Логирование**: структурированные логи с ротацией 7 дней
- **Failover поставщиков**: автоматическое переключение на backup провайдера с health checks и метриками
- **Фоновая обработка вебхуков**: периодическая повторная отправка вебхуков с экспоненциальным backoff

## Архитектура

Проект построен по принципам **Clean Architecture** с четким разделением на слои:

- **Domain**: бизнес-сущности, интерфейсы репозиториев
- **Application**: use cases, сервисы, DTO
- **Infrastructure**: реализация репозиториев, внешние API, база данных
- **Presentation**: REST API контроллеры, middleware

## Технологический стек

- **Python 3.11+**
- **FastAPI** - асинхронный веб-фреймворк
- **SQLAlchemy 2.0** - ORM для работы с базой данных
- **PostgreSQL 15+** - основная база данных
- **Redis** - кэширование и rate limiting
- **Alembic** - миграции базы данных
- **Prometheus + Grafana** - мониторинг и метрики
- **Docker + Docker Compose** - контейнеризация
- **Fal.ai API** - генерация изображений и видео

## Быстрый старт

### Предварительные требования

- Docker и Docker Compose
- API ключ от Fal.ai (получить на [fal.ai](https://fal.ai))

### Запуск с Docker Compose

1. Клонируйте репозиторий:
```bash
git clone <repository-url>
cd vis_gen
```

2. Создайте файл `.env` с настройками:
```bash
cp .env.example .env
# Отредактируйте .env, установите ваш FAL_API_KEY
```

3. Запустите сервисы:
```bash
docker-compose up -d
```

4. Проверьте работоспособность:
```bash
curl http://localhost:8000/health
```

Сервисы будут доступны по следующим адресам:
- **API**: http://localhost:8000
- **Документация API**: http://localhost:8000/docs
- **Prometheus**: http://localhost:9090
- **Grafana**: http://localhost:3000 (admin/admin)

## Конфигурация

Основные переменные окружения (полный список в `.env.example`):

| Переменная | Описание | По умолчанию |
|------------|----------|--------------|
| `DB_HOST` | Хост PostgreSQL | `postgres` |
| `DB_PORT` | Порт PostgreSQL | `5432` |
| `DB_NAME` | Имя базы данных | `vis_gen` |
| `DB_USER` | Пользователь БД | `postgres` |
| `DB_PASSWORD` | Пароль БД | `postgres` |
| `REDIS_URL` | URL Redis | `redis://redis:6379/0` |
| `EXTERNAL_FAL_API_KEY` | API ключ Fal.ai (префикс EXTERNAL_) | (обязательно) |
| `EXTERNAL_FAL_API_URL` | Базовый URL Fal.ai | `https://api.fal.ai` |
| `EXTERNAL_FAL_TIMEOUT` | Таймаут запросов (сек) | `30` |
| `EXTERNAL_FAL_MAX_RETRIES` | Максимальное количество повторных попыток | `3` |
| `EXTERNAL_PROVIDERS` | Список провайдеров через запятую | `fal.ai,fal.ai.backup` |
| `EXTERNAL_PROVIDER_SWITCH_THRESHOLD` | Порог ошибок для переключения провайдера | `5` |
| `EXTERNAL_PROVIDER_SWITCH_COOLDOWN` | Задержка перед повторным переключением (сек) | `300` |
| `AUTH_API_KEY_HEADER` | Заголовок для API ключа | `X-API-Key` |
| `AUTH_API_KEY_LENGTH` | Длина генерируемого API ключа | `32` |
| `RATE_LIMIT_RATE_LIMIT` | Лимит запросов | `10/minute` |
| `RATE_LIMIT_BLOCK_DURATION` | Длительность блокировки при превышении (сек) | `60` |
| `RATE_LIMIT_STORAGE_URL` | Хранилище для rate limiting | `memory://` |
| `LOGGING_LEVEL` | Уровень логирования | `INFO` |
| `LOGGING_JSON_FORMAT` | Использовать JSON формат логов | `false` |
| `LOGGING_LOG_DIR` | Директория для логов | `logs` |
| `LOGGING_MAX_FILE_SIZE` | Максимальный размер лог-файла (байт) | `104857600` (100MB) |
| `LOGGING_BACKUP_COUNT` | Количество ротируемых файлов | `7` |
| `METRICS_ENABLED` | Включить сбор метрик Prometheus | `true` |
| `METRICS_PORT` | Порт для метрик | `9090` |
| `METRICS_PATH` | Путь для метрик | `/metrics` |
| `EXTERNAL_PAYMENT_WEBHOOK_URL` | URL для отправки вебхуков оплаты | `https://example.com/webhook` |
| `EXTERNAL_PAYMENT_WEBHOOK_SECRET` | Секрет для подписи вебхуков | `your_webhook_secret` |
| `APP_MODE` | Режим работы приложения (`api` или `worker`) | `api` |

## Документация

Проект включает подробную документацию по всем аспектам разработки и эксплуатации:

### Основная документация

- **[API Documentation](docs/API.md)** - полное описание всех эндпоинтов, примеры запросов и ответов
- **[Architecture](docs/ARCHITECTURE.md)** - архитектурные решения, диаграммы компонентов и потоков данных
- **[Deployment](docs/DEPLOYMENT.md)** - инструкции по развертыванию в различных окружениях

### Техническая документация

- **[Configuration](docs/CONFIGURATION.md)** - подробное описание конфигурационных файлов и переменных окружения
- **[Testing](docs/TESTING.md)** - руководство по запуску тестов, написанию новых тестов и использованию фикстур
- **[Metrics & Monitoring](docs/METRICS.md)** - описание системы метрик Prometheus, мониторинга и алертинга

### Swagger/OpenAPI

Автоматически генерируемая документация доступна через Swagger UI:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc
- **OpenAPI Schema**: http://localhost:8000/openapi.json

Документация включает:
- Детальные описания всех эндпоинтов
- Pydantic модели запросов и ответов
- Примеры запросов с заполненными данными
- Коды ответов и возможные ошибки

## API Endpoints

Полная документация по API доступна в [docs/API.md](docs/API.md).

### Аутентификация
Все запросы (кроме `/health`, `/metrics`, `/webhook/balance`, `/docs`, `/openapi.json`, `/`) требуют заголовок `X-API-Key`.

### Основные endpoints

#### Пользователи
- `GET /api/v1/user/balance` - получить баланс текущего пользователя
- `GET /api/v1/user/tasks` - получить задачи пользователя с пагинацией
- `POST /api/v1/user/generate-api-key` - сгенерировать новый API ключ (в разработке)

#### Генерация контента
- `POST /api/v1/generate/image` - сгенерировать изображение по промпту или изображению
- `POST /api/v1/generate/video` - сгенерировать видео по промпту или изображению
- `GET /api/v1/tasks/{task_id}/status` - получить статус задачи генерации
- `GET /api/v1/tasks/{task_id}/result` - получить результат задачи (если завершена)

#### Вебхуки
- `POST /api/v1/webhook/balance` - вебхук для пополнения баланса пользователя
- `GET /api/v1/webhook/{webhook_id}/status` - статус доставки вебхука

#### Мониторинг
- `GET /health` - проверка здоровья сервиса
- `GET /metrics` - метрики Prometheus в текстовом формате

### Примеры запросов

#### Генерация изображения
```bash
curl -X POST http://localhost:8000/api/v1/generate/image \
  -H "X-API-Key: ваш_api_ключ" \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "A beautiful sunset over mountains",
    "generation_type": "image_from_prompt"
  }'
```

#### Пополнение баланса через вебхук
```bash
curl -X POST http://localhost:8000/api/v1/webhook/balance \
  -H "Content-Type: application/json" \
  -d '{
    "external_user_id": "user-123",
    "amount": 100
  }'
```

## Разработка

### Установка для разработки

1. Установите Python 3.11+ и uv:
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

2. Установите зависимости:
```bash
uv sync
```

3. Настройте базу данных:
```bash
# Создайте базу данных PostgreSQL
createdb vis_gen

# Примените миграции
alembic upgrade head
```

4. Запустите сервис:
```bash
uvicorn src.main:app --reload
```

### Запуск тестов
```bash
pytest tests/ -v
```

### Создание миграций
```bash
alembic revision --autogenerate -m "Описание изменений"
alembic upgrade head
```

## Мониторинг

### Метрики Prometheus
Сервис предоставляет следующие метрики:

- `http_requests_total` - общее количество HTTP запросов
- `http_request_duration_seconds` - длительность HTTP запросов
- `generation_requests_total` - количество запросов на генерацию
- `generation_cost_total` - общая стоимость генераций в токенах
- `user_balance` - баланс пользователей
- `errors_total` - количество ошибок по типам
- `pending_tasks` - количество задач в очереди
- `webhook_deliveries_total` - количество доставленных вебхуков
- `webhook_retries_total` - количество повторных попыток отправки вебхуков
- `webhook_delivery_duration_seconds` - длительность доставки вебхуков
- `pending_webhooks` - количество вебхуков в статусе RETRYING
- `provider_switches_total` - количество переключений между провайдерами
- `provider_status` - статус провайдеров (0=HEALTHY, 1=UNHEALTHY, 2=DEAD)
- `dead_letter_tasks` - количество задач в dead letter queue

### Дашборды Grafana
Импортируйте готовые дашборды из директории `grafana/dashboards/` или создайте свои на основе метрик.

## Обработка ошибок

Система включает многоуровневую обработку ошибок:

1. **Кастомные исключения**: Иерархия исключений (`DomainError`, `ApplicationError`, `InfrastructureError`) для точной классификации ошибок.
2. **Retry с экспоненциальным backoff**: Автоматические повторные попытки для внешних API с настраиваемыми стратегиями ожидания (exponential, exponential_jitter, fixed, random).
3. **Circuit breaker**: Защита от каскадных сбоев через `RetryManager`.
4. **Dead letter queue**: Задачи, исчерпавшие максимальное количество попыток, перемещаются в dead letter queue с сохранением причины сбоя.
5. **Логирование**: Все ошибки логируются с контекстом для последующего анализа.
6. **Метрики**: Счётчики ошибок по типам для мониторинга.

Примеры кастомных исключений:
- `UserNotFoundError`, `InsufficientBalanceError` (доменные)
- `ExternalServiceError`, `ProviderUnavailableError` (прикладные)
- `DatabaseError`, `WebhookDeliveryError` (инфраструктурные)

## Производительность

- **Время ответа API**: < 5 секунд
- **Rate limiting**: 10 запросов в минуту на пользователя
- **Максимальный размер файла**: 10MB
- **Поддержка**: асинхронная обработка до 1000 одновременных запросов

## Безопасность

- Аутентификация по API ключу (32 символа)
- Валидация всех входных данных
- Rate limiting для предотвращения DDoS атак
- Логирование всех запросов для аудита
- Хеширование чувствительных данных

## Лицензия

MIT License

## Контакты

Для вопросов и предложений создавайте issue в репозитории проекта.