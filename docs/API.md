# API Documentation

VisGen предоставляет REST API для генерации изображений и видео, управления пользователями и обработки вебхуков.

## Базовый URL

При локальном развёртывании:
```
http://localhost:8000
```

В продакшене замените на ваш домен.

## Аутентификация

Большинство эндпоинтов требуют аутентификации по API ключу. Ключ должен передаваться в заголовке `X-API-Key`.

Пример заголовка:
```
X-API-Key: 7a7e6470-91c9-47dc-b213-04848d6489b2
```

Исключения (не требуют аутентификации):
- `GET /health`
- `GET /metrics`
- `POST /api/v1/webhook/balance`
- `GET /` (корневой эндпоинт)
- `GET /docs` (документация Swagger)
- `GET /openapi.json` (спецификация OpenAPI)

## Rate Limiting

На все аутентифицированные эндпоинты применяется rate limiting: **10 запросов в минуту** на один API ключ. При превышении лимита возвращается HTTP 429 с заголовком `Retry-After`. Блокировка длится 60 секунд.

## Эндпоинты

### Мониторинг

#### `GET /health`
Проверка здоровья сервиса.

**Ответ:**
```json
{
  "status": "healthy",
  "timestamp": "2026-04-10T03:40:00Z"
}
```

#### `GET /metrics`
Метрики Prometheus в текстовом формате.

### Пользователи

#### `GET /api/v1/user/balance`
Получить баланс текущего пользователя.

**Заголовки:**
- `X-API-Key` (обязательно)

**Ответ:**
```json
{
  "user_id": "550e8400-e29b-41d4-a716-446655440000",
  "balance": 1500,
  "currency": "tokens"
}
```

**Ошибки:**
- `401 Unauthorized` – неверный или отсутствующий API ключ.

#### `GET /api/v1/user/tasks`
Получить список задач генерации текущего пользователя.

**Параметры запроса (query):**
- `limit` (опционально, по умолчанию 10) – максимальное количество задач.
- `offset` (опционально, по умолчанию 0) – смещение для пагинации.

**Ответ:**
```json
{
  "tasks": [
    {
      "id": "550e8400-e29b-41d4-a716-446655440001",
      "prompt": "A beautiful sunset",
      "generation_type": "image_from_prompt",
      "status": "completed",
      "created_at": "2026-04-10T03:30:00Z",
      "completed_at": "2026-04-10T03:31:00Z",
      "output_url": "https://cdn.fal.ai/...",
      "cost": 100
    }
  ],
  "total": 5
}
```

### Генерация контента

#### `POST /api/v1/generate/image`
Запустить асинхронную генерацию изображения.

**Заголовки:**
- `X-API-Key` (обязательно)
- `Content-Type: application/json`

**Тело запроса:**
```json
{
  "prompt": "A beautiful sunset over mountains",
  "generation_type": "image_from_prompt",
  "image_url": "https://example.com/input.jpg"  // опционально, для image_to_image
}
```

**Поля:**
- `prompt` (строка, обязательно) – текстовое описание.
- `generation_type` (строка, обязательно) – один из: `image_from_prompt`, `image_to_image`.
- `image_url` (строка, опционально) – URL исходного изображения для image_to_image.

**Ответ (202 Accepted):**
```json
{
  "task_id": "550e8400-e29b-41d4-a716-446655440002",
  "status": "pending",
  "estimated_cost": 100,
  "message": "Generation task created"
}
```

**Ошибки:**
- `400 Bad Request` – неверные параметры запроса.
- `402 Payment Required` – недостаточно баланса.
- `429 Too Many Requests` – превышен rate limit.

#### `POST /api/v1/generate/video`
Запустить асинхронную генерацию видео.

**Тело запроса:**
```json
{
  "prompt": "A beautiful sunset over mountains",
  "generation_type": "video_from_prompt",
  "image_url": "https://example.com/input.jpg"  // опционально, для video_from_image
}
```

**Поля:** аналогично генерации изображения, `generation_type`: `video_from_prompt`, `video_from_image`.

**Ответ:** аналогично генерации изображения.

#### `GET /api/v1/tasks/{task_id}/status`
Получить статус задачи генерации.

**Параметры пути:**
- `task_id` (строка) – идентификатор задачи.

**Ответ:**
```json
{
  "task_id": "550e8400-e29b-41d4-a716-446655440002",
  "status": "completed",
  "progress": 100,
  "output_url": "https://cdn.fal.ai/...",
  "error_message": null,
  "created_at": "2026-04-10T03:30:00Z",
  "updated_at": "2026-04-10T03:31:00Z"
}
```

**Возможные статусы:** `pending`, `processing`, `completed`, `failed`, `dead_letter`.

#### `GET /api/v1/tasks/{task_id}/result`
Получить результат задачи (если статус `completed`). В текущей реализации возвращает тот же ответ, что и статус, но может быть расширен для прямого скачивания файла.

### Вебхуки

#### `POST /api/v1/webhook/balance`
Вебхук для пополнения баланса пользователя. Используется внешними платежными системами.

**Заголовки:**
- `Content-Type: application/json`

**Тело запроса:**
```json
{
  "external_user_id": "user-123",
  "amount": 500,
  "transaction_id": "txn_789",
  "signature": "hmac_sha256_signature"  // опционально, если настроена проверка подписи
}
```

**Поля:**
- `external_user_id` (строка, обязательно) – внешний идентификатор пользователя.
- `amount` (целое число, обязательно) – количество токенов для пополнения (положительное).
- `transaction_id` (строка, опционально) – идентификатор транзакции во внешней системе.
- `signature` (строка, опционально) – подпись запроса для верификации.

**Ответ (200 OK):**
```json
{
  "success": true,
  "user_id": "550e8400-e29b-41d4-a716-446655440000",
  "new_balance": 2000,
  "message": "Balance updated successfully"
}
```

**Ошибки:**
- `400 Bad Request` – неверные данные (отрицательная сумма, отсутствует external_user_id).
- `404 Not Found` – пользователь с таким external_user_id не найден.

#### `GET /api/v1/webhook/{webhook_id}/status`
Получить статус доставки вебхука.

**Параметры пути:**
- `webhook_id` (строка) – идентификатор вебхука.

**Ответ:**
```json
{
  "webhook_id": "550e8400-e29b-41d4-a716-446655440003",
  "status": "delivered",
  "delivery_attempts": 1,
  "last_attempt_at": "2026-04-10T03:35:00Z",
  "next_retry_at": null,
  "response_status": 200,
  "response_body": "OK"
}
```

**Возможные статусы:** `pending`, `delivered`, `failed`, `retrying`.

### Корневой эндпоинт

#### `GET /`
Информация о сервисе.

**Ответ:**
```json
{
  "service": "VisGen Content Generation API",
  "version": "1.0.0",
  "docs": "/docs",
  "health": "/health"
}
```

## Коды ошибок

- `400` – Неверный запрос (валидация входных данных).
- `401` – Не авторизован (отсутствует или неверный API ключ).
- `402` – Недостаточно баланса.
- `404` – Ресурс не найден (пользователь, задача, вебхук).
- `429` – Слишком много запросов (rate limit).
- `500` – Внутренняя ошибка сервера.
- `502` – Ошибка внешнего сервиса (Fal.ai недоступен).
- `503` – Сервис временно недоступен (например, все провайдеры неработоспособны).

## Примеры использования

### Генерация изображения через cURL

```bash
curl -X POST http://localhost:8000/api/v1/generate/image \
  -H "X-API-Key: ваш_api_ключ" \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "A cyberpunk city at night",
    "generation_type": "image_from_prompt"
  }'
```

### Проверка статуса задачи

```bash
curl -H "X-API-Key: ваш_api_ключ" \
  http://localhost:8000/api/v1/tasks/550e8400-e29b-41d4-a716-446655440002/status
```

### Пополнение баланса через вебхук

```bash
curl -X POST http://localhost:8000/api/v1/webhook/balance \
  -H "Content-Type: application/json" \
  -d '{
    "external_user_id": "user-123",
    "amount": 1000
  }'
```

## Интерактивная документация

После запуска сервиса доступна интерактивная документация Swagger UI:
- http://localhost:8000/docs

Спецификация OpenAPI:
- http://localhost:8000/openapi.json

## Примечания

1. Все идентификаторы (task_id, webhook_id) – UUID версии 4.
2. Время возвращается в формате ISO 8601 (UTC).
3. Баланс измеряется в токенах (tokens), где 1 токен ≈ 1 запрос к Fal.ai (стоимость зависит от типа генерации).
4. Задачи генерации обрабатываются асинхронно: после создания задачи возвращается `task_id`, по которому можно отслеживать статус.
5. При исчерпании попыток задача перемещается в dead letter queue (статус `dead_letter`).