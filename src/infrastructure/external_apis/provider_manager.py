import asyncio
import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import Enum
from typing import Any

import fal_client

from src.domain.entities.generation_task import GenerationType
from src.domain.services.content_provider import ContentProvider
from src.infrastructure.config.external import external_api_settings
from src.infrastructure.metrics.prometheus_metrics import metrics_collector
from src.shared.utils.retry import API_RETRY_CONFIG, with_retry

logger = logging.getLogger(__name__)


class ProviderStatus(Enum):
    """Статусы провайдера генерации контента."""
    
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    OFFLINE = "offline"


@dataclass
class ProviderHealth:
    """Метрики здоровья провайдера.
    
    Атрибуты:
        provider: Имя провайдера.
        status: Текущий статус провайдера.
        last_check: Время последней проверки здоровья.
        failure_count: Количество последовательных неудач.
        success_count: Количество успешных операций.
        avg_response_time: Среднее время ответа в секундах.
        last_error: Сообщение последней ошибки (если есть).
    """
    provider: str
    status: ProviderStatus
    last_check: datetime
    failure_count: int = 0
    success_count: int = 0
    avg_response_time: float = 0.0
    last_error: str | None = None


class FalAIProvider(ContentProvider):
    """Провайдер Fal.ai, использующий официальную библиотеку fal-client."""

    def __init__(self, api_key: str, base_url: str = "https://api.fal.ai"):
        """Инициализирует провайдер Fal.ai.
        
        Аргументы:
            api_key: API-ключ для доступа к Fal.ai.
            base_url: Базовый URL API (по умолчанию https://api.fal.ai).
        """
        self.api_key = api_key
        self.base_url = base_url
        self.name = "fal.ai"
        # Initialize fal-client async client
        self.client = fal_client.AsyncClient(key=api_key)

    def get_name(self) -> str:
        """Возвращает имя провайдера.
        
        Возвращает:
            Имя провайдера (строка).
        """
        return self.name

    @with_retry(API_RETRY_CONFIG)
    async def generate_image(
        self, prompt: str, image_url: str | None = None
    ) -> dict[str, Any]:
        """Генерирует изображение с помощью модели fal-ai/flux/dev (текст-в-изображение или изображение-в-изображение).
        
        Аргументы:
            prompt: Текстовый промпт для генерации.
            image_url: URL исходного изображения для image-to-image (опционально).
        
        Возвращает:
            Словарь с результатом генерации.
        
        Исключения:
            Exception: В случае ошибки API.
        """
        arguments = {"prompt": prompt}
        if image_url:
            arguments["image_url"] = image_url

        try:
            result = await self.client.run(
                application="fal-ai/flux/dev",
                arguments=arguments,
                timeout=30,
            )
            # Convert result to dict format compatible with existing code
            # The result is already a dict-like object (AnyJSON)
            if isinstance(result, dict):
                return result
            else:
                # Fallback: wrap in dict
                return {"result": result, "status": "completed"}
        except Exception as e:
            logger.error(f"Fal.ai image generation failed: {e}")
            raise

    @with_retry(API_RETRY_CONFIG)
    async def generate_video(
        self, prompt: str, image_url: str | None = None
    ) -> dict[str, Any]:
        """Генерирует видео с помощью модели fal-ai/minimax-video/image-to-video.
        
        Аргументы:
            prompt: Текстовый промпт для генерации.
            image_url: URL исходного изображения для image-to-video (опционально).
        
        Возвращает:
            Словарь с результатом генерации.
        
        Исключения:
            Exception: В случае ошибки API.
        """
        arguments = {"prompt": prompt}
        if image_url:
            arguments["image_url"] = image_url

        try:
            result = await self.client.run(
                application="fal-ai/minimax-video/image-to-video",
                arguments=arguments,
                timeout=60,  # Video generation may take longer
            )
            if isinstance(result, dict):
                return result
            else:
                return {"result": result, "status": "completed"}
        except Exception as e:
            logger.error(f"Fal.ai video generation failed: {e}")
            raise

    @with_retry(API_RETRY_CONFIG)
    async def get_task_status(self, task_id: str) -> dict[str, Any]:
        """Получает статус задачи генерации.
        
        Аргументы:
            task_id: Идентификатор задачи в Fal.ai.
        
        Возвращает:
            Словарь со статусом задачи.
        
        Исключения:
            fal_client.FalClientHTTPError: Если задача не найдена.
            Exception: В случае других ошибок.
        """
        # Try both possible applications (image and video)
        applications = [
            "fal-ai/flux/dev",
            "fal-ai/minimax-video/image-to-video",
        ]
        for application in applications:
            try:
                status_result = await self.client.status(
                    application=application,
                    request_id=task_id,
                    with_logs=False,
                )
                # Convert Status object to dict
                if hasattr(status_result, "__dict__"):
                    return status_result.__dict__
                else:
                    return {"request_id": task_id, "status": str(status_result)}
            except fal_client.FalClientHTTPError as e:
                if e.status_code == 404:
                    # Task not found with this application, try next
                    continue
                else:
                    logger.error(f"HTTP error getting task status for {task_id}: {e}")
                    raise
            except Exception as e:
                logger.error(f"Failed to get task status for {task_id}: {e}")
                raise

        # If we get here, task not found in any application
        raise fal_client.FalClientHTTPError(
            f"Task {task_id} not found in any known application",
            status_code=404,
        )

    async def health_check(self) -> bool:
        """Проверяет, здоров ли провайдер, выполняя лёгкий вызов API.
        
        Возвращает:
            True, если провайдер отвечает (даже с ошибкой 404), иначе False.
        """
        try:
            # Try to get status of a non-existent request (should return 404 but prove API is reachable)
            # We'll catch specific exceptions to determine health
            await self.client.status(
                application="fal-ai/flux/dev",
                request_id="health_check_test_123",
                timeout=5,
            )
            # If we get here, the API responded (even with 404)
            return True
        except fal_client.FalClientHTTPError as e:
            # HTTP error means API is reachable but request failed (expected for non-existent ID)
            # 404 is acceptable, other errors may indicate problems
            if e.status_code == 404:
                return True
            else:
                logger.debug(f"Health check HTTP error {e.status_code}: {e}")
                return False
        except Exception as e:
            logger.debug(f"Health check failed for {self.name}: {e}")
            return False

    async def estimate_cost(self, generation_type: GenerationType) -> int:
        """Оценивает стоимость в токенах для типа генерации.
        
        Аргументы:
            generation_type: Тип генерации (изображение/видео, из промпта или изображения).
        
        Возвращает:
            Оценочное количество токенов (целое число).
        """
        # Simplified cost estimation (same as FalClient)
        costs = {
            GenerationType.IMAGE_FROM_PROMPT: 10,
            GenerationType.IMAGE_FROM_IMAGE: 15,
            GenerationType.VIDEO_FROM_PROMPT: 50,
            GenerationType.VIDEO_FROM_IMAGE: 60,
        }
        return costs.get(generation_type, 10)


class BackupFalAIProvider(FalAIProvider):
    """Резервный провайдер Fal.ai с другим API-ключом или эндпоинтом."""

    def __init__(self, api_key: str, base_url: str = "https://api.backup.fal.ai"):
        """Инициализирует резервный провайдер.
        
        Аргументы:
            api_key: API-ключ для доступа к резервному Fal.ai.
            base_url: Базовый URL резервного API (по умолчанию https://api.backup.fal.ai).
        """
        super().__init__(api_key, base_url)
        self.name = "fal.ai.backup"


class ProviderManager(ContentProvider):
    """Управляет несколькими провайдерами с возможностью отказоустойчивости."""

    def __init__(self):
        """Инициализирует менеджер провайдеров."""
        self.providers: list[ContentProvider] = []
        self.health_stats: dict[str, ProviderHealth] = {}
        self.current_provider_index = 0
        self.failure_threshold = external_api_settings.provider_switch_threshold
        self.switch_cooldown = external_api_settings.provider_switch_cooldown
        self.last_switch_time: datetime | None = None

        # Initialize providers from config
        self._initialize_providers()

    def _initialize_providers(self):
        """Инициализирует провайдеры из конфигурации."""
        # Primary Fal.ai provider
        if external_api_settings.fal_api_key:
            self.providers.append(
                FalAIProvider(
                    api_key=external_api_settings.fal_api_key,
                    base_url=external_api_settings.fal_api_url,
                )
            )

        # Backup provider (could be same API with different endpoint or different provider)
        # For simplicity, we'll create a backup with the same credentials
        # In production, this would be a different API key or service
        self.providers.append(
            BackupFalAIProvider(
                api_key=external_api_settings.fal_api_key,
                base_url=external_api_settings.fal_api_url + ".backup",
            )
        )

        # Initialize health stats
        for provider in self.providers:
            self.health_stats[provider.get_name()] = ProviderHealth(
                provider=provider.get_name(),
                status=ProviderStatus.HEALTHY,
                last_check=datetime.now(UTC),
            )
            # Initialize metrics
            self._update_provider_status_metric(
                provider.get_name(), ProviderStatus.HEALTHY
            )

    def get_current_provider(self) -> ContentProvider:
        """Возвращает текущий активный провайдер.
        
        Возвращает:
            Текущий провайдер (экземпляр ContentProvider).
        """
        return self.providers[self.current_provider_index]

    async def rotate_provider(self):
        """Переключается на следующий провайдер, если выполнены условия.
        
        Условия переключения:
            - Количество неудач текущего провайдера превышает порог.
            - Прошло достаточно времени с последнего переключения (cooldown).
        """
        if self.last_switch_time:
            time_since_switch = (
                datetime.now(UTC) - self.last_switch_time
            ).total_seconds()
            if time_since_switch < self.switch_cooldown:
                logger.debug(
                    f"Switch cooldown active: {time_since_switch:.0f}s remaining"
                )
                return

        current_provider = self.get_current_provider()
        current_health = self.health_stats[current_provider.get_name()]

        if current_health.failure_count >= self.failure_threshold:
            old_provider = current_provider.get_name()
            self.current_provider_index = (self.current_provider_index + 1) % len(
                self.providers
            )
            new_provider = self.get_current_provider().get_name()
            self.last_switch_time = datetime.now(UTC)

            logger.warning(
                f"Switching provider from {old_provider} to {new_provider} "
                f"after {current_health.failure_count} failures"
            )
            # Record metric
            metrics_collector.record_provider_switch(
                from_provider=old_provider,
                to_provider=new_provider,
            )

    async def record_success(self, provider_name: str, response_time: float):
        """Записывает успешную операцию для провайдера.
        
        Аргументы:
            provider_name: Имя провайдера.
            response_time: Время ответа в секундах.
        """
        health = self.health_stats.get(provider_name)
        if health:
            health.success_count += 1
            health.failure_count = max(0, health.failure_count - 1)
            health.avg_response_time = (
                health.avg_response_time * (health.success_count - 1) + response_time
            ) / health.success_count

            if health.failure_count == 0:
                health.status = ProviderStatus.HEALTHY
            elif health.failure_count < 3:
                health.status = ProviderStatus.DEGRADED

            health.last_check = datetime.now(UTC)
            # Update metrics
            self._update_provider_status_metric(provider_name, health.status)

    def _status_to_numeric(self, status: ProviderStatus) -> int:
        """Преобразует ProviderStatus в числовое значение для метрик.
        
        Возвращает:
            Число от 0 (OFFLINE) до 3 (HEALTHY).
        """
        mapping = {
            ProviderStatus.OFFLINE: 0,
            ProviderStatus.UNHEALTHY: 1,
            ProviderStatus.DEGRADED: 2,
            ProviderStatus.HEALTHY: 3,
        }
        return mapping.get(status, 0)

    def _update_provider_status_metric(
        self, provider_name: str, status: ProviderStatus
    ):
        """Обновляет gauge-метрику статуса провайдера.
        
        Аргументы:
            provider_name: Имя провайдера.
            status: Текущий статус провайдера.
        """
        numeric_status = self._status_to_numeric(status)
        metrics_collector.update_provider_status(provider_name, numeric_status)

    async def record_failure(self, provider_name: str, error: str):
        """Записывает неудачную операцию для провайдера.
        
        Аргументы:
            provider_name: Имя провайдера.
            error: Сообщение об ошибке.
        """
        health = self.health_stats.get(provider_name)
        if health:
            health.failure_count += 1
            health.last_error = error
            health.last_check = datetime.now(UTC)

            if health.failure_count >= self.failure_threshold:
                health.status = ProviderStatus.UNHEALTHY
            elif health.failure_count >= 3:
                health.status = ProviderStatus.DEGRADED

            logger.warning(f"Provider {provider_name} failure: {error}")
            # Update metrics
            self._update_provider_status_metric(provider_name, health.status)

    async def execute_with_failover(
        self, operation: str, *args, **kwargs
    ) -> dict[str, Any]:
        """Выполняет операцию с автоматическим переключением на резервные провайдеры.
        
        Аргументы:
            operation: Имя операции ('generate_image', 'generate_video', 'get_task_status', 'estimate_cost').
            *args: Аргументы операции.
            **kwargs: Ключевые аргументы операции.
        
        Возвращает:
            Результат операции в виде словаря.
        
        Исключения:
            Exception: Если все провайдеры не смогли выполнить операцию.
        """
        import time

        last_error = None

        for attempt in range(len(self.providers)):
            provider = self.get_current_provider()
            provider_name = provider.get_name()

            start_time = time.time()
            try:
                # Execute the operation
                if operation == "generate_image":
                    result = await provider.generate_image(*args, **kwargs)
                elif operation == "generate_video":
                    result = await provider.generate_video(*args, **kwargs)
                elif operation == "get_task_status":
                    result = await provider.get_task_status(*args, **kwargs)
                elif operation == "estimate_cost":
                    # estimate_cost returns int, wrap in dict for consistency
                    cost = await provider.estimate_cost(*args, **kwargs)
                    result = {"cost": cost}
                else:
                    raise ValueError(f"Unknown operation: {operation}")

                response_time = time.time() - start_time
                await self.record_success(provider_name, response_time)
                # Record API metric
                metrics_collector.record_api_request(
                    provider=provider_name,
                    endpoint=operation,
                    status="success",
                    duration=response_time,
                )
                return result

            except Exception as e:
                response_time = time.time() - start_time
                error_msg = str(e)
                await self.record_failure(provider_name, error_msg)
                # Record API metric
                metrics_collector.record_api_request(
                    provider=provider_name,
                    endpoint=operation,
                    status="failure",
                    duration=response_time,
                )
                last_error = e

                # Try next provider
                await self.rotate_provider()
                if attempt < len(self.providers) - 1:
                    logger.info(f"Trying next provider after failure: {error_msg}")
                    continue
                else:
                    # All providers failed
                    break

        # All providers failed
        raise Exception(
            f"All providers failed for operation {operation}. Last error: {last_error}"
        )

    # ContentProvider interface implementation
    async def generate_image(
        self, prompt: str, image_url: str | None = None
    ) -> dict[str, Any]:
        """Генерирует изображение с использованием механизма отказоустойчивости.
        
        Аргументы:
            prompt: Текстовый промпт для генерации.
            image_url: URL исходного изображения для image-to-image (опционально).
        
        Возвращает:
            Словарь с результатом генерации.
        """
        return await self.execute_with_failover("generate_image", prompt, image_url)

    async def generate_video(
        self, prompt: str, image_url: str | None = None
    ) -> dict[str, Any]:
        """Генерирует видео с использованием механизма отказоустойчивости.
        
        Аргументы:
            prompt: Текстовый промпт для генерации.
            image_url: URL исходного изображения для image-to-video (опционально).
        
        Возвращает:
            Словарь с результатом генерации.
        """
        return await self.execute_with_failover("generate_video", prompt, image_url)

    async def get_task_status(self, task_id: str) -> dict[str, Any]:
        """Получает статус задачи с использованием механизма отказоустойчивости.
        
        Аргументы:
            task_id: Идентификатор задачи в Fal.ai.
        
        Возвращает:
            Словарь со статусом задачи.
        """
        return await self.execute_with_failover("get_task_status", task_id)

    async def health_check(self) -> bool:
        """Проверяет здоровье менеджера провайдеров.
        
        Возвращает:
            True, если хотя бы один провайдер здоров, иначе False.
        """
        # Check current provider's health
        try:
            current = self.get_current_provider()
            return await current.health_check()
        except Exception:
            return False

    def get_name(self) -> str:
        """Возвращает имя этого менеджера провайдеров.
        
        Возвращает:
            Имя менеджера (строка).
        """
        return "ProviderManager"

    async def estimate_cost(self, generation_type: GenerationType) -> int:
        """Оценивает стоимость для типа генерации.
        
        Аргументы:
            generation_type: Тип генерации (изображение/видео, из промпта или изображения).
        
        Возвращает:
            Оценочное количество токенов (целое число).
        """
        result = await self.execute_with_failover("estimate_cost", generation_type)
        # execute_with_failover returns dict with "cost" key
        return result.get("cost", 10)

    async def periodic_health_check(self):
        """Периодически проверяет здоровье всех провайдеров."""
        while True:
            try:
                for provider in self.providers:
                    provider_name = provider.get_name()
                    is_healthy = await provider.health_check()

                    health = self.health_stats[provider_name]
                    health.last_check = datetime.now(UTC)

                    if is_healthy:
                        if health.status == ProviderStatus.OFFLINE:
                            health.status = ProviderStatus.HEALTHY
                            health.failure_count = 0
                            logger.info(f"Provider {provider_name} is back online")
                    else:
                        health.status = ProviderStatus.OFFLINE
                        logger.warning(f"Provider {provider_name} is offline")

                    # Update metrics after health check
                    self._update_provider_status_metric(provider_name, health.status)

                # Log health status
                healthy_providers = [
                    p
                    for p, h in self.health_stats.items()
                    if h.status in [ProviderStatus.HEALTHY, ProviderStatus.DEGRADED]
                ]
                logger.debug(f"Healthy providers: {healthy_providers}")

            except Exception as e:
                logger.error(f"Health check failed: {e}")

            await asyncio.sleep(60)  # Check every minute


# Global provider manager instance
provider_manager = ProviderManager()
