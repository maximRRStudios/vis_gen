import inspect
import logging
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from tenacity import (
    RetryError,
    after_log,
    before_sleep_log,
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
    wait_fixed,
    wait_random,
    wait_random_exponential,
)
from tenacity.stop import stop_after_delay

# Import httpx for exception types (optional, only if httpx is installed)
try:
    from httpx import HTTPStatusError, RequestError

    HTTP_ERRORS = (HTTPStatusError, RequestError, ConnectionError, TimeoutError)
except ImportError:
    HTTP_ERRORS = (ConnectionError, TimeoutError)

logger = logging.getLogger(__name__)


class RetryConfig:
    """Конфигурация поведения повторных попыток (retry).

    Атрибуты:
        max_attempts: Максимальное количество попыток (включая первоначальную).
        max_delay: Максимальная задержка между попытками в секундах.
        min_delay: Минимальная задержка между попытками в секундах.
        multiplier: Множитель для экспоненциального отката (например, 2.0 удваивает задержку с каждой попыткой).
        fixed_delay: Фиксированная задержка между попытками (переопределяет экспоненциальный откат, если задана).
        stop_after_delay_seconds: Прекратить повторные попытки после этого общего времени.
        retry_on_exceptions: Кортеж типов исключений, которые вызывают повторную попытку.
        wait_strategy: Стратегия времени ожидания между попытками.
            Варианты: "exponential", "exponential_jitter", "fixed", "random".
        jitter: Добавлять ли случайное дрожание (jitter) к времени ожидания (только для экспоненциальных стратегий).
    """

    def __init__(
        self,
        max_attempts: int = 3,
        max_delay: float = 30.0,
        min_delay: float = 1.0,
        multiplier: float = 2.0,
        fixed_delay: float | None = None,
        stop_after_delay_seconds: float | None = None,
        retry_on_exceptions: tuple = (Exception,),
        wait_strategy: str = "exponential",  # "exponential", "exponential_jitter", "fixed", "random"
        jitter: bool = True,  # Add random jitter to wait times (only for exponential strategies)
    ):
        """Инициализирует конфигурацию повторных попыток.
        
        Аргументы:
            max_attempts: Максимальное количество попыток (по умолчанию 3).
            max_delay: Максимальная задержка в секундах (по умолчанию 30.0).
            min_delay: Минимальная задержка в секундах (по умолчанию 1.0).
            multiplier: Множитель экспоненциального отката (по умолчанию 2.0).
            fixed_delay: Фиксированная задержка (по умолчанию None).
            stop_after_delay_seconds: Общее время до прекращения попыток (по умолчанию None).
            retry_on_exceptions: Типы исключений для повторной попытки (по умолчанию (Exception,)).
            wait_strategy: Стратегия ожидания (по умолчанию "exponential").
            jitter: Добавлять ли jitter (по умолчанию True).
        """
        self.max_attempts = max_attempts
        self.max_delay = max_delay
        self.min_delay = min_delay
        self.multiplier = multiplier
        self.fixed_delay = fixed_delay
        self.stop_after_delay_seconds = stop_after_delay_seconds
        self.retry_on_exceptions = retry_on_exceptions
        self.wait_strategy = wait_strategy
        self.jitter = jitter


def create_retry_decorator(config: RetryConfig) -> Callable:
    """Создаёт декоратор повторных попыток на основе конфигурации.
    
    Аргументы:
        config: Конфигурация RetryConfig.
    
    Возвращает:
        Декоратор tenacity.retry, настроенный согласно конфигурации.
    
    Исключения:
        ValueError: Если указана неизвестная стратегия ожидания.
    """
    stop_conditions = [stop_after_attempt(config.max_attempts)]

    if config.stop_after_delay_seconds:
        stop_conditions.append(stop_after_delay(config.stop_after_delay_seconds))

    # Определяем стратегию ожидания
    if config.fixed_delay:
        wait_strategy = wait_fixed(config.fixed_delay)
    elif config.wait_strategy == "exponential":
        wait_strategy = wait_exponential(
            multiplier=config.multiplier,
            min=config.min_delay,
            max=config.max_delay,
        )
    elif config.wait_strategy == "exponential_jitter":
        wait_strategy = wait_random_exponential(
            multiplier=config.multiplier,
            min=config.min_delay,
            max=config.max_delay,
        )
    elif config.wait_strategy == "random":
        wait_strategy = wait_random(min=config.min_delay, max=config.max_delay)
    else:
        raise ValueError(f"Unknown wait_strategy: {config.wait_strategy}")

    # Применяем дополнительное дрожание (jitter), если запрошено (для экспоненциальных стратегий)
    if config.jitter and config.wait_strategy in ("exponential", "exponential_jitter"):
        # wait_random_exponential уже включает jitter, поэтому обрабатываем только exponential
        if config.wait_strategy == "exponential":
            # Преобразуем в wait_random_exponential с теми же параметрами
            wait_strategy = wait_random_exponential(
                multiplier=config.multiplier,
                min=config.min_delay,
                max=config.max_delay,
            )

    return retry(
        stop=stop_conditions[0] if len(stop_conditions) == 1 else stop_conditions,
        wait=wait_strategy,
        retry=retry_if_exception_type(config.retry_on_exceptions),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        after=after_log(logger, logging.INFO),
        reraise=True,
    )


# Common retry configurations
DEFAULT_RETRY_CONFIG = RetryConfig(
    max_attempts=3,
    min_delay=1.0,
    max_delay=10.0,
    multiplier=2.0,
)

WEBHOOK_RETRY_CONFIG = RetryConfig(
    max_attempts=5,
    fixed_delay=15.0,  # 15 seconds between retries
    stop_after_delay_seconds=300,  # 5 minutes total
)

API_RETRY_CONFIG = RetryConfig(
    max_attempts=3,
    min_delay=2.0,
    max_delay=30.0,
    multiplier=2.0,
    retry_on_exceptions=HTTP_ERRORS,
    wait_strategy="exponential_jitter",
    jitter=True,
)

DATABASE_RETRY_CONFIG = RetryConfig(
    max_attempts=5,
    min_delay=0.5,
    max_delay=5.0,
    multiplier=1.5,
)


class RetryManager:
    """Менеджер повторных попыток с паттерном Circuit Breaker."""

    def __init__(self, config: RetryConfig = DEFAULT_RETRY_CONFIG):
        """Инициализирует менеджер с конфигурацией повторных попыток.
        
        Аргументы:
            config: Конфигурация RetryConfig (по умолчанию DEFAULT_RETRY_CONFIG).
        """
        self.config = config
        self.failure_count = 0
        self.circuit_open = False
        self.circuit_open_until: datetime | None = None
        self.circuit_reset_timeout = 60  # секунды

    async def execute_with_retry(
        self,
        func: Callable,
        *args,
        **kwargs,
    ) -> Any:
        """Выполняет функцию с логикой повторных попыток и circuit breaker.
        
        Аргументы:
            func: Функция для выполнения (может быть синхронной или асинхронной).
            *args: Позиционные аргументы функции.
            **kwargs: Именованные аргументы функции.
        
        Возвращает:
            Результат выполнения функции.
        
        Исключения:
            CircuitBreakerOpenError: Если circuit breaker открыт.
            RetryError: Если все повторные попытки исчерпаны.
            Любое исключение, которое может возникнуть при выполнении функции.
        """
        # Проверяем circuit breaker
        if self.circuit_open:
            if self.circuit_open_until and datetime.now(UTC) < self.circuit_open_until:
                raise CircuitBreakerOpenError("Circuit breaker is open")
            else:
                # Пытаемся сбросить circuit breaker
                self.circuit_open = False
                self.failure_count = 0

        decorator = create_retry_decorator(self.config)

        try:
            if inspect.iscoroutinefunction(func):
                result = await decorator(func)(*args, **kwargs)
            else:
                result = decorator(func)(*args, **kwargs)

            # Успех — сбрасываем счётчик неудач
            self.failure_count = 0
            return result

        except RetryError as e:
            # Все повторные попытки исчерпаны
            self.failure_count += 1

            # Открываем circuit breaker, если слишком много неудач
            if self.failure_count >= 3:
                self.circuit_open = True
                self.circuit_open_until = datetime.now(UTC) + timedelta(
                    seconds=self.circuit_reset_timeout
                )
                logger.warning(
                    f"Circuit breaker opened after {self.failure_count} failures. "
                    f"Will reset at {self.circuit_open_until}"
                )

            raise e.last_attempt.exception() from e

        except Exception:
            # Неповторяемое исключение
            self.failure_count += 1

            # Открываем circuit breaker, если слишком много неудач
            if self.failure_count >= 3:
                self.circuit_open = True
                self.circuit_open_until = datetime.now(UTC) + timedelta(
                    seconds=self.circuit_reset_timeout
                )
                logger.warning(
                    f"Circuit breaker opened after {self.failure_count} failures. "
                    f"Will reset at {self.circuit_open_until}"
                )
            raise


class CircuitBreakerOpenError(Exception):
    """Исключение, возникающее при открытом circuit breaker."""
    pass


# Utility functions
async def retry_async(
    func: Callable,
    config: RetryConfig = DEFAULT_RETRY_CONFIG,
    *args,
    **kwargs,
) -> Any:
    """Удобная функция для асинхронных повторных попыток.
    
    Аргументы:
        func: Асинхронная функция для выполнения.
        config: Конфигурация повторных попыток (по умолчанию DEFAULT_RETRY_CONFIG).
        *args: Позиционные аргументы функции.
        **kwargs: Именованные аргументы функции.
    
    Возвращает:
        Результат выполнения функции.
    """
    manager = RetryManager(config)
    return await manager.execute_with_retry(func, *args, **kwargs)


def retry_sync(
    func: Callable,
    config: RetryConfig = DEFAULT_RETRY_CONFIG,
    *args,
    **kwargs,
) -> Any:
    """Удобная функция для синхронных повторных попыток.
    
    Аргументы:
        func: Синхронная функция для выполнения.
        config: Конфигурация повторных попыток (по умолчанию DEFAULT_RETRY_CONFIG).
        *args: Позиционные аргументы функции.
        **kwargs: Именованные аргументы функции.
    
    Возвращает:
        Результат выполнения функции.
    """
    manager = RetryManager(config)
    return manager.execute_with_retry(func, *args, **kwargs)


# Decorators for common use cases
def with_retry(config: RetryConfig = DEFAULT_RETRY_CONFIG):
    """Фабрика декораторов для логики повторных попыток.
    
    Аргументы:
        config: Конфигурация повторных попыток (по умолчанию DEFAULT_RETRY_CONFIG).
    
    Возвращает:
        Декоратор, который оборачивает функцию логикой повторных попыток.
    """

    def decorator(func: Callable):
        if inspect.iscoroutinefunction(func):

            async def async_wrapper(*args, **kwargs):
                return await retry_async(func, config, *args, **kwargs)

            return async_wrapper
        else:

            def sync_wrapper(*args, **kwargs):
                return retry_sync(func, config, *args, **kwargs)

            return sync_wrapper

    return decorator


@with_retry(WEBHOOK_RETRY_CONFIG)
async def deliver_webhook_with_retry(url: str, payload: dict) -> dict:
    """Доставляет вебхук с логикой повторных попыток.
    
    Аргументы:
        url: URL вебхука.
        payload: Тело запроса (словарь).
    
    Возвращает:
        Ответ сервера в виде словаря.
    
    Исключения:
        httpx.HTTPStatusError: Если статус ответа не 2xx.
    """
    import httpx

    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.post(url, json=payload)
        response.raise_for_status()
        return response.json()


@with_retry(API_RETRY_CONFIG)
async def call_external_api_with_retry(url: str, method: str = "GET", **kwargs) -> dict:
    """Вызывает внешний API с логикой повторных попыток.
    
    Аргументы:
        url: URL API.
        method: HTTP‑метод (GET или POST).
        **kwargs: Дополнительные аргументы для httpx (например, headers, json).
    
    Возвращает:
        Ответ API в виде словаря.
    
    Исключения:
        httpx.HTTPStatusError: Если статус ответа не 2xx.
        ValueError: Если указан неподдерживаемый метод.
    """
    import httpx

    async with httpx.AsyncClient(timeout=30) as client:
        if method.upper() == "GET":
            response = await client.get(url, **kwargs)
        elif method.upper() == "POST":
            response = await client.post(url, **kwargs)
        else:
            raise ValueError(f"Unsupported method: {method}")
        response.raise_for_status()
        return response.json()
