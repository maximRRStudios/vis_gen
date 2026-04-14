import time
from collections.abc import Callable
from functools import wraps

from prometheus_client import Counter, Gauge, Histogram, Summary, generate_latest
from prometheus_client.registry import CollectorRegistry

from src.infrastructure.config.metrics import metrics_settings


class MetricsCollector:
    """Сборщик метрик Prometheus для мониторинга приложения VisGen.
    
    Содержит метрики для HTTP-запросов, генерации контента, пользователей,
    внешних API, ошибок, очередей задач и вебхуков.
    """

    def __init__(self):
        """Инициализирует сборщик метрик с настройками из конфигурации."""
        self.registry = CollectorRegistry()
        self.namespace = metrics_settings.namespace
        self.subsystem = metrics_settings.subsystem

        # HTTP metrics
        self.http_requests_total = Counter(
            name="http_requests_total",
            documentation="Total HTTP requests",
            labelnames=["method", "endpoint", "status"],
            namespace=self.namespace,
            subsystem=self.subsystem,
            registry=self.registry,
        )

        self.http_request_duration_seconds = Histogram(
            name="http_request_duration_seconds",
            documentation="HTTP request duration in seconds",
            labelnames=["method", "endpoint"],
            buckets=(0.01, 0.05, 0.1, 0.5, 1.0, 5.0),
            namespace=self.namespace,
            subsystem=self.subsystem,
            registry=self.registry,
        )

        # Generation metrics
        self.generation_requests_total = Counter(
            name="generation_requests_total",
            documentation="Total generation requests",
            labelnames=["type", "status"],
            namespace=self.namespace,
            subsystem=self.subsystem,
            registry=self.registry,
        )

        self.generation_cost_total = Counter(
            name="generation_cost_total",
            documentation="Total cost of generations in tokens",
            labelnames=["type"],
            namespace=self.namespace,
            subsystem=self.subsystem,
            registry=self.registry,
        )

        self.generation_duration_seconds = Histogram(
            name="generation_duration_seconds",
            documentation="Generation duration in seconds",
            labelnames=["type"],
            buckets=(1.0, 5.0, 10.0, 30.0, 60.0, 120.0),
            namespace=self.namespace,
            subsystem=self.subsystem,
            registry=self.registry,
        )

        # User metrics
        self.user_balance = Gauge(
            name="user_balance",
            documentation="User balance in tokens",
            labelnames=["user_id"],
            namespace=self.namespace,
            subsystem=self.subsystem,
            registry=self.registry,
        )

        self.active_users = Gauge(
            name="active_users",
            documentation="Number of active users",
            namespace=self.namespace,
            subsystem=self.subsystem,
            registry=self.registry,
        )

        # API metrics
        self.api_requests_total = Counter(
            name="api_requests_total",
            documentation="Total external API requests",
            labelnames=["provider", "endpoint", "status"],
            namespace=self.namespace,
            subsystem=self.subsystem,
            registry=self.registry,
        )

        self.api_request_duration_seconds = Summary(
            name="api_request_duration_seconds",
            documentation="External API request duration in seconds",
            labelnames=["provider", "endpoint"],
            namespace=self.namespace,
            subsystem=self.subsystem,
            registry=self.registry,
        )

        # Error metrics
        self.errors_total = Counter(
            name="errors_total",
            documentation="Total errors",
            labelnames=["type", "source"],
            namespace=self.namespace,
            subsystem=self.subsystem,
            registry=self.registry,
        )

        # Queue metrics
        self.pending_tasks = Gauge(
            name="pending_tasks",
            documentation="Number of pending generation tasks",
            labelnames=["status"],
            namespace=self.namespace,
            subsystem=self.subsystem,
            registry=self.registry,
        )

        # Webhook metrics
        self.webhook_deliveries_total = Counter(
            name="webhook_deliveries_total",
            documentation="Total webhook delivery attempts",
            labelnames=["status", "external_user_id"],
            namespace=self.namespace,
            subsystem=self.subsystem,
            registry=self.registry,
        )
        self.webhook_retries_total = Counter(
            name="webhook_retries_total",
            documentation="Total webhook retry attempts",
            labelnames=["webhook_id", "external_user_id"],
            namespace=self.namespace,
            subsystem=self.subsystem,
            registry=self.registry,
        )
        self.webhook_delivery_duration_seconds = Histogram(
            name="webhook_delivery_duration_seconds",
            documentation="Webhook delivery duration in seconds",
            labelnames=["status"],
            buckets=(0.01, 0.05, 0.1, 0.5, 1.0, 5.0, 10.0),
            namespace=self.namespace,
            subsystem=self.subsystem,
            registry=self.registry,
        )
        self.pending_webhooks = Gauge(
            name="pending_webhooks",
            documentation="Number of pending webhooks by status",
            labelnames=["status"],
            namespace=self.namespace,
            subsystem=self.subsystem,
            registry=self.registry,
        )

        # Provider failover metrics
        self.provider_switches_total = Counter(
            name="provider_switches_total",
            documentation="Total provider switches due to failures",
            labelnames=["from_provider", "to_provider"],
            namespace=self.namespace,
            subsystem=self.subsystem,
            registry=self.registry,
        )
        self.provider_status = Gauge(
            name="provider_status",
            documentation="Current status of a provider (0=offline, 1=unhealthy, 2=degraded, 3=healthy)",
            labelnames=["provider"],
            namespace=self.namespace,
            subsystem=self.subsystem,
            registry=self.registry,
        )

    def record_http_request(
        self, method: str, endpoint: str, status: int, duration: float
    ):
        """Записывает метрики HTTP-запроса.
        
        Аргументы:
            method: HTTP-метод (GET, POST и т.д.).
            endpoint: Эндпоинт (например, '/generate/image').
            status: HTTP-статус ответа (200, 404, 500 и т.д.).
            duration: Длительность запроса в секундах.
        """
        self.http_requests_total.labels(
            method=method, endpoint=endpoint, status=status
        ).inc()
        self.http_request_duration_seconds.labels(
            method=method, endpoint=endpoint
        ).observe(duration)

    def record_generation_request(
        self, gen_type: str, status: str, cost: int, duration: float
    ):
        """Записывает метрики запроса генерации контента.
        
        Аргументы:
            gen_type: Тип генерации ('image', 'video' и т.д.).
            status: Статус ('success', 'error').
            cost: Стоимость в токенах.
            duration: Длительность генерации в секундах.
        """
        self.generation_requests_total.labels(type=gen_type, status=status).inc()
        self.generation_cost_total.labels(type=gen_type).inc(cost)
        self.generation_duration_seconds.labels(type=gen_type).observe(duration)

    def record_api_request(
        self, provider: str, endpoint: str, status: str, duration: float
    ):
        """Записывает метрики запроса к внешнему API.
        
        Аргументы:
            provider: Имя провайдера (например, 'fal.ai').
            endpoint: Эндпоинт API (например, 'generate_image').
            status: Статус запроса ('success', 'failure').
            duration: Длительность запроса в секундах.
        """
        self.api_requests_total.labels(
            provider=provider, endpoint=endpoint, status=status
        ).inc()
        self.api_request_duration_seconds.labels(
            provider=provider, endpoint=endpoint
        ).observe(duration)

    def record_error(self, error_type: str, source: str):
        """Записывает метрику ошибки.
        
        Аргументы:
            error_type: Тип ошибки (например, 'ValidationError', 'ExternalServiceError').
            source: Источник ошибки (например, 'api', 'generation').
        """
        self.errors_total.labels(type=error_type, source=source).inc()

    def update_user_balance(self, user_id: str, balance: int):
        """Обновляет метрику баланса пользователя.
        
        Аргументы:
            user_id: Идентификатор пользователя.
            balance: Текущий баланс в токенах.
        """
        self.user_balance.labels(user_id=user_id).set(balance)

    def update_active_users(self, count: int):
        """Обновляет метрику количества активных пользователей.
        
        Аргументы:
            count: Количество активных пользователей.
        """
        self.active_users.set(count)

    def update_pending_tasks(self, status: str, count: int):
        """Обновляет метрику количества задач в ожидании по статусу.
        
        Аргументы:
            status: Статус задачи ('pending', 'processing', 'completed', 'failed').
            count: Количество задач с данным статусом.
        """
        self.pending_tasks.labels(status=status).set(count)

    def record_webhook_delivery(
        self,
        status: str,
        external_user_id: str,
        duration: float,
    ):
        """Записывает метрику попытки доставки вебхука.
        
        Аргументы:
            status: Статус доставки ('delivered', 'failed', 'retrying').
            external_user_id: Внешний идентификатор пользователя.
            duration: Длительность доставки в секундах.
        """
        self.webhook_deliveries_total.labels(
            status=status,
            external_user_id=external_user_id,
        ).inc()
        self.webhook_delivery_duration_seconds.labels(status=status).observe(duration)

    def record_webhook_retry(self, webhook_id: str, external_user_id: str):
        """Записывает метрику повторной попытки доставки вебхука.
        
        Аргументы:
            webhook_id: Идентификатор вебхука.
            external_user_id: Внешний идентификатор пользователя.
        """
        self.webhook_retries_total.labels(
            webhook_id=webhook_id,
            external_user_id=external_user_id,
        ).inc()

    def record_provider_switch(self, from_provider: str, to_provider: str):
        """Записывает метрику переключения провайдера из-за сбоев.
        
        Аргументы:
            from_provider: Имя предыдущего провайдера.
            to_provider: Имя нового провайдера.
        """
        self.provider_switches_total.labels(
            from_provider=from_provider,
            to_provider=to_provider,
        ).inc()

    def update_provider_status(self, provider: str, status_value: int):
        """Обновляет метрику статуса провайдера.
        
        Аргументы:
            provider: Имя провайдера.
            status_value: Числовое значение статуса (0=offline, 1=unhealthy, 2=degraded, 3=healthy).
        """
        self.provider_status.labels(provider=provider).set(status_value)

    def update_pending_webhooks(self, status: str, count: int):
        """Обновляет метрику количества вебхуков в ожидании по статусу.
        
        Аргументы:
            status: Статус вебхука ('pending', 'retrying', 'failed').
            count: Количество вебхуков с данным статусом.
        """
        self.pending_webhooks.labels(status=status).set(count)

    def get_metrics(self) -> bytes:
        """Возвращает метрики в формате Prometheus.
        
        Возвращает:
            Байтовую строку с метриками в формате Prometheus.
        """
        return generate_latest(self.registry)


# Global metrics collector instance
metrics_collector = MetricsCollector()


def http_metrics_middleware(endpoint: str):
    """Декоратор для сбора HTTP-метрик эндпоинтов FastAPI.
    
    Аргументы:
        endpoint: Имя эндпоинта (например, '/generate/image').
    
    Возвращает:
        Декоратор, который оборачивает функцию и записывает метрики.
    """

    def decorator(func: Callable):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            start_time = time.time()
            try:
                response = await func(*args, **kwargs)
                status_code = getattr(response, "status_code", 200)
                duration = time.time() - start_time
                metrics_collector.record_http_request(
                    method="GET",  # TODO: получить реальный метод
                    endpoint=endpoint,
                    status=status_code,
                    duration=duration,
                )
                return response
            except Exception as e:
                duration = time.time() - start_time
                metrics_collector.record_http_request(
                    method="GET",
                    endpoint=endpoint,
                    status=500,
                    duration=duration,
                )
                metrics_collector.record_error(
                    error_type=type(e).__name__,
                    source=endpoint,
                )
                raise

        return wrapper

    return decorator


def track_generation_metrics(gen_type: str):
    """Декоратор для отслеживания метрик генерации контента.
    
    Аргументы:
        gen_type: Тип генерации ('image', 'video').
    
    Возвращает:
        Декоратор, который оборачивает функцию и записывает метрики генерации.
    """

    def decorator(func: Callable):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            start_time = time.time()
            try:
                result = await func(*args, **kwargs)
                duration = time.time() - start_time
                # Извлекаем стоимость из результата, если доступна
                cost = getattr(result, "cost", 0)
                metrics_collector.record_generation_request(
                    gen_type=gen_type,
                    status="success",
                    cost=cost,
                    duration=duration,
                )
                return result
            except Exception as e:
                duration = time.time() - start_time
                metrics_collector.record_generation_request(
                    gen_type=gen_type,
                    status="error",
                    cost=0,
                    duration=duration,
                )
                metrics_collector.record_error(
                    error_type=type(e).__name__,
                    source=f"generation_{gen_type}",
                )
                raise

        return wrapper

    return decorator
