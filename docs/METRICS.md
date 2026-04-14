# Метрики и мониторинг

В этом документе описана система метрик и мониторинга проекта VisGen, основанная на Prometheus.

## Обзор

Проект использует Prometheus для сбора метрик и мониторинга производительности. Все метрики экспортируются через эндпоинт `/metrics` и могут быть визуализированы с помощью Grafana.

## Архитектура мониторинга

```
┌─────────────┐    scrape    ┌─────────────┐    query    ┌──────────┐
│   VisGen    │─────────────▶│  Prometheus │────────────▶│  Grafana │
│   API       │   (10s)      │             │             │          │
└─────────────┘              └─────────────┘             └──────────┘
       │                            │
       │                            │ scrape
       ▼                            ▼
┌─────────────┐              ┌─────────────┐
│  PostgreSQL │              │    Redis    │
│  Exporter   │              │   Exporter  │
└─────────────┘              └─────────────┘
```

## Доступные метрики

### HTTP метрики

| Метрика | Тип | Метки | Описание |
|---------|-----|-------|----------|
| `vis_gen_api_http_requests_total` | Counter | `method`, `endpoint`, `status` | Общее количество HTTP запросов |
| `vis_gen_api_http_request_duration_seconds` | Histogram | `method`, `endpoint` | Длительность HTTP запросов в секундах |

**Пример:**
```
vis_gen_api_http_requests_total{method="GET", endpoint="/health", status="200"} 42
vis_gen_api_http_request_duration_seconds_bucket{method="POST", endpoint="/api/v1/generate/image", le="0.1"} 10
```

### Метрики генерации контента

| Метрика | Тип | Метки | Описание |
|---------|-----|-------|----------|
| `vis_gen_api_generation_requests_total` | Counter | `type`, `status` | Общее количество запросов на генерацию |
| `vis_gen_api_generation_cost_total` | Counter | `type` | Общая стоимость генерации в токенах |
| `vis_gen_api_generation_duration_seconds` | Histogram | `type` | Длительность генерации в секундах |

**Типы генерации:**
- `image_from_prompt` - изображение из текстового промпта
- `image_from_image` - изображение из изображения + промпт
- `video_from_prompt` - видео из текстового промпта
- `video_from_image` - видео из изображения + промпт

**Статусы:**
- `success` - успешная генерация
- `failed` - ошибка генерации
- `insufficient_balance` - недостаточно баланса
- `rate_limited` - превышен лимит запросов

### Пользовательские метрики

| Метрика | Тип | Метки | Описание |
|---------|-----|-------|----------|
| `vis_gen_api_user_balance` | Gauge | `user_id` | Баланс пользователя в токенах |
| `vis_gen_api_active_users` | Gauge | - | Количество активных пользователей |

### Метрики внешних API

| Метрика | Тип | Метки | Описание |
|---------|-----|-------|----------|
| `vis_gen_api_api_requests_total` | Counter | `provider`, `endpoint`, `status` | Запросы к внешним API |
| `vis_gen_api_api_request_duration_seconds` | Summary | `provider`, `endpoint` | Длительность запросов к внешним API |

**Провайдеры:**
- `fal.ai` - основной провайдер Fal.ai
- `fal.ai.backup` - резервный провайдер

### Метрики ошибок

| Метрика | Тип | Метки | Описание |
|---------|-----|-------|----------|
| `vis_gen_api_errors_total` | Counter | `type`, `source` | Общее количество ошибок |

**Типы ошибок:**
- `validation` - ошибки валидации
- `authentication` - ошибки аутентификации
- `authorization` - ошибки авторизации
- `external_api` - ошибки внешних API
- `database` - ошибки базы данных
- `internal` - внутренние ошибки сервера

### Метрики очередей

| Метрика | Тип | Метки | Описание |
|---------|-----|-------|----------|
| `vis_gen_api_pending_tasks` | Gauge | `status` | Количество задач в очереди |

**Статусы задач:**
- `created` - создана
- `processing` - в обработке
- `completed` - завершена
- `failed` - ошибка
- `dead_letter` - в dead letter очереди

### Метрики вебхуков

| Метрика | Тип | Метки | Описание |
|---------|-----|-------|----------|
| `vis_gen_api_webhook_deliveries_total` | Counter | `status`, `external_user_id` | Попытки доставки вебхуков |
| `vis_gen_api_webhook_retries_total` | Counter | `webhook_id`, `external_user_id` | Повторные попытки доставки |
| `vis_gen_api_webhook_delivery_duration_seconds` | Histogram | `status` | Длительность доставки вебхуков |
| `vis_gen_api_pending_webhooks` | Gauge | `status` | Количество ожидающих вебхуков |

**Статусы вебхуков:**
- `pending` - ожидает отправки
- `delivered` - успешно доставлен
- `failed` - ошибка доставки
- `retrying` - повторная попытка

### Метрики фейловера провайдеров

| Метрика | Тип | Метки | Описание |
|---------|-----|-------|----------|
| `vis_gen_api_provider_switches_total` | Counter | `from_provider`, `to_provider` | Переключения между провайдерами |
| `vis_gen_api_provider_status` | Gauge | `provider` | Статус провайдера |

**Статусы провайдеров:**
- `0` - offline (оффлайн)
- `1` - unhealthy (нездоров)
- `2` - degraded (деградировал)
- `3` - healthy (здоров)

## Настройка Prometheus

### Конфигурация

Файл `prometheus.yml` содержит настройки для сбора метрик:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: 'vis_gen_api'
    static_configs:
      - targets: ['api:8000']  # Адрес API сервиса
    metrics_path: '/metrics'
    scrape_interval: 10s
    scrape_timeout: 5s

  - job_name: 'postgres'
    static_configs:
      - targets: ['postgres:9187']  # PostgreSQL exporter
    scrape_interval: 30s

  - job_name: 'redis'
    static_configs:
      - targets: ['redis:9121']  # Redis exporter
    scrape_interval: 30s
```

### Запуск с Docker Compose

Проект включает готовую конфигурацию Docker Compose для запуска стека мониторинга:

```bash
# Запуск всего стека (API + мониторинг)
docker-compose up -d

# Только мониторинг
docker-compose up -d prometheus grafana postgres-exporter redis-exporter
```

Сервисы будут доступны по адресам:
- **Prometheus**: http://localhost:9090
- **Grafana**: http://localhost:3000 (admin/admin)
- **API метрики**: http://localhost:8000/metrics

## Настройка Grafana

### Импорт дашбордов

1. Откройте Grafana по адресу http://localhost:3000
2. Войдите с учетными данными по умолчанию (admin/admin)
3. Перейдите в Configuration → Data Sources
4. Добавьте новый источник данных Prometheus:
   - URL: http://prometheus:9090
   - Access: Server (Default)

### Готовые дашборды

Проект включает предварительно настроенные дашборды:

1. **Обзор API** - ключевые метрики производительности API
2. **Мониторинг генерации** - метрики генерации контента
3. **Мониторинг пользователей** - активность пользователей и балансы
4. **Мониторинг ошибок** - отслеживание ошибок и исключений
5. **Мониторинг очередей** - задачи и вебхуки в очередях

## Использование метрик в коде

### Декораторы для сбора метрик

Проект предоставляет декораторы для автоматического сбора метрик:

```python
from src.infrastructure.metrics.prometheus_metrics import (
    http_metrics_middleware,
    track_generation_metrics,
)

# Для HTTP эндпоинтов
@app.get("/api/v1/user/balance")
@http_metrics_middleware("/api/v1/user/balance")
async def get_user_balance(user: CurrentUser):
    # Метрики будут собраны автоматически
    pass

# Для операций генерации
@track_generation_metrics("image_from_prompt")
async def generate_image(prompt: str):
    # Метрики генерации будут собраны автоматически
    pass
```

### Ручное обновление метрик

```python
from src.infrastructure.metrics.prometheus_metrics import metrics_collector

# Обновление баланса пользователя
metrics_collector.update_user_balance(user_id="123", balance=1000)

# Запись ошибки
metrics_collector.record_error(error_type="external_api", source="fal.ai")

# Обновление статуса провайдера
metrics_collector.update_provider_status(provider="fal.ai", status_value=3)  # healthy
```

## Алертинг

### Правила алертинга

Файл `alert.rules.yml` содержит правила для алертинга:

```yaml
groups:
  - name: vis_gen_alerts
    rules:
      - alert: HighErrorRate
        expr: rate(vis_gen_api_errors_total[5m]) > 0.1
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Высокий уровень ошибок"
          description: "Уровень ошибок превысил 10% за последние 5 минут"

      - alert: APIHighLatency
        expr: histogram_quantile(0.95, rate(vis_gen_api_http_request_duration_seconds_bucket[5m])) > 1
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Высокая задержка API"
          description: "95-й перцентиль задержки API превысил 1 секунду"

      - alert: ProviderUnhealthy
        expr: vis_gen_api_provider_status{provider="fal.ai"} < 2
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Провайдер нездоров"
          description: "Статус провайдера fal.ai ниже 2 (degraded или unhealthy)"
```

### Интеграция с Alertmanager

Для отправки уведомлений настройте Alertmanager:

```yaml
# alertmanager.yml
route:
  group_by: ['alertname']
  group_wait: 10s
  group_interval: 10s
  repeat_interval: 1h
  receiver: 'webhook'

receivers:
  - name: 'webhook'
    webhook_configs:
      - url: 'http://webhook:5000/alert'
        send_resolved: true
```

## Best Practices

### 1. Именование метрик
- Используйте нижнее подчеркивание для разделения слов
- Начинайте с названия приложения (`vis_gen_api`)
- Используйте суффиксы для типов метрик (`_total`, `_seconds`, `_bytes`)

### 2. Метки (labels)
- Используйте метки для многомерных данных
- Избегайте высококардинальных меток (например, user_id для всех пользователей)
- Группируйте похожие значения (например, статусы HTTP 2xx, 3xx, 4xx, 5xx)

### 3. Гистограммы vs Summary
- Используйте гистограммы для запросов с известными диапазонами
- Используйте Summary для произвольных распределений
- Настраивайте buckets в соответствии с ожидаемым распределением

### 4. Производительность
- Не создавайте метрики в горячих путях без необходимости
- Используйте кэширование для часто обновляемых метрик
- Ограничьте количество уникальных комбинаций меток

## Отладка метрик

### Просмотр метрик

```bash
# Прямой запрос к эндпоинту метрик
curl http://localhost:8000/metrics

# Фильтрация определенных метрик
curl http://localhost:8000/metrics | grep "vis_gen_api_http_requests_total"

# Запрос через Prometheus API
curl "http://localhost:9090/api/v1/query?query=vis_gen_api_http_requests_total"
```

### Проверка конфигурации Prometheus

```bash
# Проверка синтаксиса конфигурации
promtool check config prometheus.yml

# Проверка правил
promtool check rules alert.rules.yml
```

### Логирование метрик

```python
import logging

logger = logging.getLogger(__name__)

# Логирование при обновлении метрик
def record_metric_with_logging(metric_name, **labels):
    logger.info(f"Updating metric {metric_name} with labels {labels}")
    # Обновление метрики
```

## Расширение системы метрик

### Добавление новой метрики

1. Добавьте метрику в `MetricsCollector.__init__`:

```python
self.custom_metric = Counter(
    name="custom_metric_total",
    documentation="Total custom operations",
    labelnames=["operation", "status"],
    namespace=self.namespace,
    subsystem=self.subsystem,
    registry=self.registry,
)
```

2. Добавьте метод для обновления метрики:

```python
def record_custom_operation(self, operation: str, status: str):
    self.custom_metric.labels(operation=operation, status=status).inc()
```

3. Используйте метрику в коде:

```python
metrics_collector.record_custom_operation(operation="import", status="success")
```

### Кастомные экспортеры

Для мониторинга дополнительных сервисов можно добавить экспортеры:

```yaml
# В prometheus.yml
- job_name: 'custom_exporter'
  static_configs:
    - targets: ['custom-exporter:9100']
  scrape_interval: 30s
```

## Ресурсы

- [Prometheus Documentation](https://prometheus.io/docs/introduction/overview/)
- [Grafana Documentation](https://grafana.com/docs/)
- [Prometheus Client Python](https://github.com/prometheus/client_python)
- [Monitoring Microservices](https://microservices.io/patterns/observability/)