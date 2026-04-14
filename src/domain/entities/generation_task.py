import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import Enum
from typing import Any


class GenerationType(Enum):
    """Типы генерации контента.

    Значения:
        IMAGE_FROM_PROMPT: Генерация изображения по текстовому промпту.
        IMAGE_FROM_IMAGE: Генерация изображения на основе исходного изображения.
        VIDEO_FROM_PROMPT: Генерация видео по текстовому промпту.
        VIDEO_FROM_IMAGE: Генерация видео на основе исходного изображения.
    """
    IMAGE_FROM_PROMPT = "image_from_prompt"
    IMAGE_FROM_IMAGE = "image_from_image"
    VIDEO_FROM_PROMPT = "video_from_prompt"
    VIDEO_FROM_IMAGE = "video_from_image"


class TaskStatus(Enum):
    """Статусы задачи генерации.

    Значения:
        CREATED: Задача создана, но еще не поставлена в очередь.
        QUEUED: Задача поставлена в очередь на обработку.
        PROCESSING: Задача обрабатывается внешним провайдером.
        COMPLETED: Задача успешно завершена, получен результат.
        FAILED: Задача завершилась с ошибкой.
        DEAD_LETTER: Задача перемещена в dead letter queue после исчерпания попыток повтора.
    """
    CREATED = "created"
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    DEAD_LETTER = "dead_letter"  # Task moved to dead letter queue after max retries


@dataclass
class GenerationTask:
    """Сущность задачи генерации контента.

    Атрибуты:
        id: Уникальный идентификатор задачи.
        user_id: Идентификатор пользователя, создавшего задачу.
        generation_type: Тип генерации (см. GenerationType).
        status: Текущий статус задачи (см. TaskStatus).
        prompt: Текстовый промпт для генерации (опционально).
        input_image_url: URL исходного изображения (опционально).
        output_url: URL сгенерированного контента (опционально).
        cost: Стоимость генерации в токенах.
        provider: Имя внешнего провайдера (по умолчанию "fal.ai").
        provider_task_id: Идентификатор задачи у провайдера (опционально).
        task_metadata: Дополнительные метаданные задачи.
        error_message: Сообщение об ошибке (если статус FAILED).
        retry_count: Количество выполненных попыток повтора.
        max_retries: Максимальное количество попыток повтора.
        dead_letter_reason: Причина перемещения в dead letter queue (опционально).
        dead_letter_at: Время перемещения в dead letter queue (опционально).
        created_at: Время создания задачи.
        updated_at: Время последнего обновления задачи.
        completed_at: Время завершения задачи (опционально).
    """
    id: uuid.UUID = field(default_factory=uuid.uuid4)
    user_id: uuid.UUID = field(default_factory=uuid.uuid4)
    generation_type: GenerationType = field(default=GenerationType.IMAGE_FROM_PROMPT)
    status: TaskStatus = field(default=TaskStatus.CREATED)
    prompt: str | None = field(default=None)
    input_image_url: str | None = field(default=None)
    output_url: str | None = field(default=None)
    cost: int = field(default=0)
    provider: str = field(default="fal.ai")
    provider_task_id: str | None = field(default=None)
    task_metadata: dict[str, Any] = field(default_factory=dict)
    error_message: str | None = field(default=None)
    retry_count: int = field(default=0)
    max_retries: int = field(default=3)
    dead_letter_reason: str | None = field(default=None)
    dead_letter_at: datetime | None = field(default=None)
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    completed_at: datetime | None = field(default=None)

    def mark_queued(self) -> None:
        """Переводит задачу в статус QUEUED (поставлена в очередь)."""
        self.status = TaskStatus.QUEUED
        self.updated_at = datetime.now(UTC)

    def mark_processing(self) -> None:
        """Переводит задачу в статус PROCESSING (обрабатывается)."""
        self.status = TaskStatus.PROCESSING
        self.updated_at = datetime.now(UTC)

    def mark_completed(self, output_url: str) -> None:
        """Переводит задачу в статус COMPLETED (успешно завершена).

        Аргументы:
            output_url: URL сгенерированного контента.
        """
        self.status = TaskStatus.COMPLETED
        self.output_url = output_url
        self.completed_at = datetime.now(UTC)
        self.updated_at = datetime.now(UTC)

    def mark_failed(self, error_message: str) -> None:
        """Переводит задачу в статус FAILED (завершена с ошибкой).

        Аргументы:
            error_message: Сообщение об ошибке.
        """
        self.status = TaskStatus.FAILED
        self.error_message = error_message
        self.updated_at = datetime.now(UTC)

    def increment_retry(self) -> None:
        """Увеличивает счетчик попыток повтора на единицу."""
        self.retry_count += 1
        self.updated_at = datetime.now(UTC)

    def can_retry(self) -> bool:
        """Проверяет, возможен ли повторный запуск задачи.

        Возвращает:
            True, если количество попыток меньше максимального.
        """
        return self.retry_count < self.max_retries

    def mark_dead_letter(self, reason: str) -> None:
        """Перемещает задачу в dead letter queue после исчерпания попыток повтора.

        Аргументы:
            reason: Причина перемещения.
        """
        self.status = TaskStatus.DEAD_LETTER
        self.dead_letter_reason = reason
        self.dead_letter_at = datetime.now(UTC)
        self.updated_at = datetime.now(UTC)
