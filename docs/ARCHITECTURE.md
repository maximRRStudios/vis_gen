# Архитектура VisGen

VisGen построен по принципам **Clean Architecture** с чётким разделением ответственности между слоями. Система спроектирована для масштабирования, отказоустойчивости и лёгкого тестирования.

## Слои архитектуры

### 1. Domain (Домен)
Содержит бизнес-сущности, правила и интерфейсы репозиториев. Не зависит от внешних фреймворков и библиотек.

**Сущности:**
- `User` – пользователь с балансом и идентификатором.
- `GenerationTask` – задача генерации контента (изображение/видео).
- `WebhookDelivery` – доставка вебхука.

**Интерфейсы репозиториев:**
- `UserRepository`
- `GenerationTaskRepository`
- `WebhookRepository`

### 2. Application (Приложение)
Содержит use cases (сценарии использования), сервисы и DTO. Координирует работу домена и инфраструктуры.

**Use cases:**
- `GenerateContentUseCase` – создание задачи генерации.
- `ProcessGenerationTaskUseCase` – обработка задачи генерации.
- `ProcessWebhookUseCase` – обработка вебхука пополнения баланса.
- `DeliverWebhookUseCase` – доставка вебхука с retry логикой.
- `RetryFailedWebhooksUseCase` – повторная отправка неудачных вебхуков.

**Сервисы:**
- `GenerationWorker` – фоновый воркер для обработки задач.
- `WebhookWorker` – фоновый воркер для доставки вебхуков.

### 3. Infrastructure (Инфраструктура)
Реализация интерфейсов домена, работа с внешними системами, базами данных, API.

**Внешние API:**
- `FalClient` – клиент для Fal.ai API.
- `ProviderManager` – менеджер провайдеров с failover.
- `FalAIProvider`, `BackupFalAIProvider` – реализации провайдеров.

**База данных:**
- `SQLAlchemy` модели (`UserModel`, `GenerationTaskModel`, `WebhookDeliveryModel`).
- Асинхронные репозитории (`UserRepositoryImpl`, `GenerationTaskRepositoryImpl`, `WebhookRepositoryImpl`).
- Миграции через `Alembic`.

**Другие компоненты:**
- `MetricsCollector` – сбор метрик Prometheus.
- `RateLimitMiddleware` – ограничение частоты запросов.
- `AuthenticationMiddleware` – аутентификация по API ключу.
- `RequestLoggingMiddleware` – логирование HTTP запросов.

### 4. Presentation (Представление)
REST API на основе FastAPI, обработка HTTP запросов, валидация, сериализация.

**Эндпоинты:**
- Генерация контента (`/api/v1/generate/image`, `/api/v1/generate/video`).
- Управление пользователями (`/api/v1/user/balance`, `/api/v1/user/tasks`).
- Вебхуки (`/api/v1/webhook/balance`).
- Мониторинг (`/health`, `/metrics`).

## Диаграмма потоков данных

```mermaid
flowchart TD
    Client[Клиент] --> API[FastAPI]
    
    subgraph Presentation
        API --> Auth[AuthenticationMiddleware]
        API --> RateLimit[RateLimitMiddleware]
        API --> Logging[RequestLoggingMiddleware]
    end
    
    subgraph Application
        API --> GenerateUC[GenerateContentUseCase]
        API --> ProcessWebhookUC[ProcessWebhookUseCase]
        GenerateUC --> Worker[GenerationWorker]
        Worker --> ProcessTaskUC[ProcessGenerationTaskUseCase]
        WebhookWorker --> DeliverWebhookUC[DeliverWebhookUseCase]
    end
    
    subgraph Infrastructure
        ProcessTaskUC --> ProviderManager[ProviderManager]
        ProviderManager --> FalAI[FalAIProvider]
        ProviderManager --> BackupFalAI[BackupFalAIProvider]
        FalAI --> ExternalAPI[Fal.ai API]
        
        GenerateUC --> TaskRepo[GenerationTaskRepositoryImpl]
        ProcessTaskUC --> TaskRepo
        GenerateUC --> UserRepo[UserRepositoryImpl]
        ProcessWebhookUC --> UserRepo
        ProcessWebhookUC --> WebhookRepo[WebhookRepositoryImpl]
        DeliverWebhookUC --> WebhookRepo
        
        TaskRepo --> DB[(PostgreSQL)]
        UserRepo --> DB
        WebhookRepo --> DB
    end
    
    subgraph Monitoring
        Metrics[MetricsCollector] --> Prometheus[Prometheus]
        Prometheus --> Grafana[Grafana]
        Logging --> File[Лог-файлы]
    end
```

## Диаграмма компонентов Clean Architecture

```mermaid
graph TB
    subgraph External
        FalAI[Fal.ai API]
        PaymentSystem[Платёжная система]
    end
    
    subgraph Infrastructure
        DB[PostgreSQL]
        Redis[Redis]
        Providers[Провайдеры]
        Repositories[Реализации репозиториев]
    end
    
    subgraph Application
        UseCases[Use Cases]
        Services[Сервисы]
        DTO[DTO]
    end
    
    subgraph Domain
        Entities[Сущности]
        RepositoryInterfaces[Интерфейсы репозиториев]
        BusinessRules[Бизнес-правила]
    end
    
    subgraph Presentation
        Controllers[Контроллеры FastAPI]
        Middleware[Middleware]
    end
    
    Controllers --> UseCases
    UseCases --> RepositoryInterfaces
    UseCases --> Entities
    RepositoryInterfaces -.-> Repositories
    Repositories --> DB
    Repositories --> Redis
    UseCases --> Providers
    Providers --> FalAI
    Middleware --> Controllers
    Services --> UseCases
```

## Поток обработки запроса на генерацию изображения

1. **Клиент** отправляет `POST /api/v1/generate/image` с промптом и API ключом.
2. **AuthenticationMiddleware** проверяет API ключ, извлекает пользователя.
3. **RateLimitMiddleware** проверяет лимит запросов для пользователя.
4. **RequestLoggingMiddleware** логирует запрос.
5. **Эндпоинт** вызывает `GenerateContentUseCase`.
6. **Use case** проверяет баланс пользователя, создаёт задачу `GenerationTask` со статусом `PENDING`, сохраняет в БД через `GenerationTaskRepository`.
7. **Use case** возвращает `task_id` и статус `202 Accepted`.
8. **GenerationWorker** (фоновый процесс) периодически опрашивает БД на наличие задач `PENDING`.
9. Для каждой задачи worker вызывает `ProcessGenerationTaskUseCase`.
10. **ProcessGenerationTaskUseCase** получает задачу, вызывает `ProviderManager.execute_with_failover` для генерации через Fal.ai.
11. **ProviderManager** выбирает текущего провайдера (FalAIProvider), выполняет запрос с retry логикой.
12. При успехе обновляет задачу статусом `COMPLETED` и сохраняет `output_url`.
13. При ошибке (после исчерпания попыток) задача перемещается в **dead letter queue** (статус `DEAD_LETTER`).
14. Клиент может запросить статус задачи через `GET /api/v1/tasks/{task_id}/status`.

## Поток обработки вебхука пополнения баланса

1. **Внешняя платёжная система** отправляет `POST /api/v1/webhook/balance` с `external_user_id` и `amount`.
2. **Эндпоинт** вызывает `ProcessWebhookUseCase`.
3. **Use case** находит пользователя по `external_user_id`, добавляет баланс, сохраняет изменения.
4. Создаётся запись `WebhookDelivery` для подтверждения доставки (если настроен URL вебхука).
5. **WebhookWorker** периодически обрабатывает вебхуки со статусом `PENDING` или `RETRYING`.
6. **DeliverWebhookUseCase** отправляет вебхук на внешний URL с экспоненциальным backoff.
7. При успешной доставке статус обновляется на `DELIVERED`, при ошибке – на `RETRYING` с увеличением счётчика попыток.

## Масштабирование

- **Горизонтальное масштабирование**: можно запускать несколько экземпляров API за балансировщиком нагрузки.
- **Фоновые воркеры**: `GenerationWorker` и `WebhookWorker` могут работать на отдельных нодах.
- **База данных**: PostgreSQL с репликацией для чтения.
- **Кэширование**: Redis для rate limiting и кэширования результатов.
- **Мониторинг**: Prometheus + Grafana для сбора метрик и алертинга.

## Отказоустойчивость

- **Failover провайдеров**: автоматическое переключение на backup провайдер при сбоях.
- **Retry механизмы**: экспоненциальный backoff с джиттером для внешних API и вебхуков.
- **Circuit breaker**: предотвращение каскадных сбоев.
- **Dead letter queue**: изоляция неудачных задач для последующего анализа.
- **Health checks**: периодическая проверка здоровья провайдеров и внешних сервисов.

## Тестирование

- **Unit-тесты**: для доменных сущностей и use cases.
- **Интеграционные тесты**: для репозиториев и внешних API (с моками).
- **E2E тесты**: для полного цикла генерации (с тестовым ключом Fal.ai).
- **Нагрузочное тестирование**: с помощью locust/k6 для проверки rate limiting и производительности.