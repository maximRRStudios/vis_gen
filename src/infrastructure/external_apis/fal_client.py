import logging
from dataclasses import dataclass
from typing import Any

import httpx
from httpx import HTTPStatusError, Timeout
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from src.domain.entities.generation_task import GenerationType
from src.infrastructure.config.external import external_api_settings

logger = logging.getLogger(__name__)


@dataclass
class FalImageGenerationRequest:
    """Запрос на генерацию изображения через Fal.ai.

    Атрибуты:
        prompt: Текстовый промпт для генерации.
        image_url: URL исходного изображения (опционально, для image-to-image).
        model: Модель генерации (по умолчанию "fal-ai/wan-25-preview").
        size: Размер выходного изображения (по умолчанию "1024x1024").
        num_images: Количество генерируемых изображений (по умолчанию 1).
    """
    prompt: str
    image_url: str | None = None
    model: str = "fal-ai/wan-25-preview"
    size: str = "1024x1024"
    num_images: int = 1


@dataclass
class FalVideoGenerationRequest:
    """Запрос на генерацию видео через Fal.ai.

    Атрибуты:
        prompt: Текстовый промпт для генерации.
        image_url: URL исходного изображения (опционально, для image-to-video).
        model: Модель генерации (по умолчанию "fal-ai/wan-25-preview/image-to-video").
        duration: Длительность видео в секундах (по умолчанию 4).
        fps: Кадров в секунду (по умолчанию 8).
    """
    prompt: str
    image_url: str | None = None
    model: str = "fal-ai/wan-25-preview/image-to-video"
    duration: int = 4
    fps: int = 8


@dataclass
class FalGenerationResponse:
    """Ответ от Fal.ai на запрос генерации.

    Атрибуты:
        task_id: Идентификатор задачи у провайдера.
        status: Статус задачи (например, "pending", "completed", "failed").
        output_url: URL сгенерированного контента (опционально).
        error: Сообщение об ошибке (опционально).
        metadata: Дополнительные метаданные ответа.
    """
    task_id: str
    status: str
    output_url: str | None = None
    error: str | None = None
    metadata: dict[str, Any] = None


class FalClient:
    """Клиент для взаимодействия с Fal.ai API.

    Обеспечивает генерацию изображений и видео, проверку статуса задач,
    автоматические повторные попытки при сетевых ошибках.
    """
    def __init__(self):
        """Инициализирует клиент с настройками из конфигурации."""
        self.api_key = external_api_settings.fal_api_key
        self.base_url = external_api_settings.fal_api_url
        self.timeout = Timeout(external_api_settings.fal_timeout)
        self.max_retries = external_api_settings.fal_max_retries
        self.client = httpx.AsyncClient(
            base_url=self.base_url,
            headers={
                "Authorization": f"Key {self.api_key}",
                "Content-Type": "application/json",
            },
            timeout=self.timeout,
        )

    async def close(self):
        """Закрывает HTTP-клиент, освобождает ресурсы."""
        await self.client.aclose()

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((httpx.RequestError, HTTPStatusError)),
    )
    async def generate_image(
        self, request: FalImageGenerationRequest
    ) -> FalGenerationResponse:
        """Генерирует изображение по промпту или изображение+промпт.

        Аргументы:
            request: Запрос на генерацию изображения.

        Возвращает:
            Ответ от Fal.ai с идентификатором задачи, статусом и URL результата.

        Исключения:
            httpx.RequestError: Ошибка сетевого запроса.
            HTTPStatusError: Ошибка HTTP статуса (4xx/5xx).
        """
        endpoint = "/v1/fal-ai/wan-25-preview"
        payload = {
            "prompt": request.prompt,
            "image_url": request.image_url,
            "num_images": request.num_images,
            "size": request.size,
        }
        payload = {k: v for k, v in payload.items() if v is not None}

        try:
            response = await self.client.post(endpoint, json=payload)
            response.raise_for_status()
            data = response.json()

            return FalGenerationResponse(
                task_id=data.get("request_id", ""),
                status=data.get("status", "pending"),
                output_url=(
                    data.get("images", [{}])[0].get("url")
                    if data.get("images")
                    else None
                ),
                metadata=data,
            )
        except Exception as e:
            logger.error(f"Fal.ai image generation failed: {e}")
            raise

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((httpx.RequestError, HTTPStatusError)),
    )
    async def generate_video(
        self, request: FalVideoGenerationRequest
    ) -> FalGenerationResponse:
        """Генерирует видео по промпту или изображение+промпт.

        Аргументы:
            request: Запрос на генерацию видео.

        Возвращает:
            Ответ от Fal.ai с идентификатором задачи, статусом и URL результата.

        Исключения:
            httpx.RequestError: Ошибка сетевого запроса.
            HTTPStatusError: Ошибка HTTP статуса (4xx/5xx).
        """
        endpoint = "/v1/fal-ai/wan-25-preview/image-to-video"
        payload = {
            "prompt": request.prompt,
            "image_url": request.image_url,
            "duration": request.duration,
            "fps": request.fps,
        }
        payload = {k: v for k, v in payload.items() if v is not None}

        try:
            response = await self.client.post(endpoint, json=payload)
            response.raise_for_status()
            data = response.json()

            return FalGenerationResponse(
                task_id=data.get("request_id", ""),
                status=data.get("status", "pending"),
                output_url=data.get("video", {}).get("url"),
                metadata=data,
            )
        except Exception as e:
            logger.error(f"Fal.ai video generation failed: {e}")
            raise

    async def get_task_status(self, task_id: str) -> FalGenerationResponse:
        """Проверяет статус задачи генерации.

        Аргументы:
            task_id: Идентификатор задачи у провайдера.

        Возвращает:
            Ответ с текущим статусом, URL результата (если есть) и метаданными.
        """
        endpoint = f"/v1/requests/{task_id}"
        try:
            response = await self.client.get(endpoint)
            response.raise_for_status()
            data = response.json()

            output_url = None
            if data.get("status") == "COMPLETED":
                if data.get("output", {}).get("images"):
                    output_url = data["output"]["images"][0].get("url")
                elif data.get("output", {}).get("video"):
                    output_url = data["output"]["video"].get("url")

            return FalGenerationResponse(
                task_id=task_id,
                status=data.get("status", "unknown"),
                output_url=output_url,
                error=data.get("error"),
                metadata=data,
            )
        except Exception as e:
            logger.error(f"Fal.ai task status check failed: {e}")
            raise

    async def estimate_cost(self, generation_type: GenerationType) -> int:
        """Estimate cost in tokens for a generation type"""
        # Simplified cost estimation
        costs = {
            GenerationType.IMAGE_FROM_PROMPT: 10,
            GenerationType.IMAGE_FROM_IMAGE: 15,
            GenerationType.VIDEO_FROM_PROMPT: 50,
            GenerationType.VIDEO_FROM_IMAGE: 60,
        }
        return costs.get(generation_type, 10)
