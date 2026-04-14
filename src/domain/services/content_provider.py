from abc import ABC, abstractmethod
from typing import Any

from src.domain.entities.generation_task import GenerationType


class ContentProvider(ABC):
    """Абстрактный базовый класс для провайдеров генерации контента.

    Определяет интерфейс, который должны реализовывать все провайдеры
    (например, Fal.ai, другие AI-сервисы).
    """

    @abstractmethod
    async def generate_image(
        self, prompt: str, image_url: str | None = None
    ) -> dict[str, Any]:
        """Генерация изображения по текстовому промпту или изображению.

        Аргументы:
            prompt: Текстовое описание желаемого изображения.
            image_url: Опциональный URL исходного изображения для image-to-image.

        Возвращает:
            Словарь с результатом генерации, содержащий как минимум поля:
            - task_id: идентификатор задачи у провайдера
            - status: статус задачи
            - output_url: URL сгенерированного изображения (если готово)
        """
        pass

    @abstractmethod
    async def generate_video(
        self, prompt: str, image_url: str | None = None
    ) -> dict[str, Any]:
        """Генерация видео по текстовому промпту или изображению.

        Аргументы:
            prompt: Текстовое описание желаемого видео.
            image_url: Опциональный URL исходного изображения для image-to-video.

        Возвращает:
            Словарь с результатом генерации, аналогичный generate_image.
        """
        pass

    @abstractmethod
    async def get_task_status(self, task_id: str) -> dict[str, Any]:
        """Получение статуса задачи по её идентификатору у провайдера.

        Аргументы:
            task_id: Идентификатор задачи, выданный провайдером.

        Возвращает:
            Словарь с информацией о статусе задачи.
        """
        pass

    @abstractmethod
    async def health_check(self) -> bool:
        """Проверка здоровья провайдера.

        Возвращает:
            True, если провайдер доступен и функционирует нормально, иначе False.
        """
        pass

    @abstractmethod
    def get_name(self) -> str:
        """Возвращает имя провайдера (например, 'fal.ai', 'backup-fal.ai').

        Возвращает:
            Строковое имя провайдера.
        """
        pass

    @abstractmethod
    async def estimate_cost(self, generation_type: GenerationType) -> int:
        """Оценка стоимости генерации для заданного типа.

        Аргументы:
            generation_type: Тип генерации (IMAGE_FROM_PROMPT, VIDEO_FROM_IMAGE и т.д.)

        Возвращает:
            Оценочная стоимость в условных единицах (токенах, кредитах).
        """
        pass
