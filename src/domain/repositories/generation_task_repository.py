import uuid
from abc import ABC, abstractmethod

from src.domain.entities.generation_task import GenerationTask, TaskStatus


class GenerationTaskRepository(ABC):
    """Абстрактный репозиторий для работы с задачами генерации контента.

    Определяет контракт для операций CRUD и специализированных запросов
    над сущностями GenerationTask.
    """
    @abstractmethod
    async def get_by_id(self, task_id: uuid.UUID) -> GenerationTask | None:
        """Получает задачу по её идентификатору.

        Аргументы:
            task_id: UUID задачи.

        Возвращает:
            Задачу или None, если не найдена.
        """
        pass

    @abstractmethod
    async def get_by_provider_task_id(
        self, provider_task_id: str
    ) -> GenerationTask | None:
        """Получает задачу по идентификатору, выданному внешним провайдером.

        Аргументы:
            provider_task_id: Идентификатор задачи у провайдера (например, Fal.ai).

        Возвращает:
            Задачу или None, если не найдена.
        """
        pass

    @abstractmethod
    async def get_by_user_id(
        self,
        user_id: uuid.UUID,
        limit: int = 100,
        offset: int = 0,
    ) -> list[GenerationTask]:
        """Получает список задач, принадлежащих указанному пользователю.

        Аргументы:
            user_id: UUID пользователя.
            limit: Максимальное количество возвращаемых задач.
            offset: Смещение для пагинации.

        Возвращает:
            Список задач пользователя.
        """
        pass

    @abstractmethod
    async def get_pending_tasks(self, limit: int = 100) -> list[GenerationTask]:
        """Получает задачи со статусом PENDING, готовые к обработке.

        Аргументы:
            limit: Максимальное количество возвращаемых задач.

        Возвращает:
            Список ожидающих задач.
        """
        pass

    @abstractmethod
    async def create(self, task: GenerationTask) -> GenerationTask:
        """Создаёт новую задачу.

        Аргументы:
            task: Сущность задачи для сохранения.

        Возвращает:
            Сохранённую задачу (с заполненными полями, такими как id).
        """
        pass

    @abstractmethod
    async def update(self, task: GenerationTask) -> GenerationTask:
        """Обновляет существующую задачу.

        Аргументы:
            task: Сущность задачи с обновлёнными полями.

        Возвращает:
            Обновлённую задачу.
        """
        pass

    @abstractmethod
    async def update_status(
        self,
        task_id: uuid.UUID,
        status: TaskStatus,
        output_url: str | None = None,
        error_message: str | None = None,
    ) -> GenerationTask:
        """Обновляет статус задачи и связанные поля.

        Аргументы:
            task_id: UUID задачи.
            status: Новый статус.
            output_url: URL результата генерации (для статуса COMPLETED).
            error_message: Сообщение об ошибке (для статуса FAILED).

        Возвращает:
            Обновлённую задачу.
        """
        pass

    @abstractmethod
    async def delete(self, task_id: uuid.UUID) -> bool:
        """Удаляет задачу по идентификатору.

        Аргументы:
            task_id: UUID задачи.

        Возвращает:
            True, если удаление успешно, иначе False.
        """
        pass

    @abstractmethod
    async def get_dead_letter_tasks(self, limit: int = 100) -> list[GenerationTask]:
        """Получает задачи со статусом DEAD_LETTER для мониторинга.

        Аргументы:
            limit: Максимальное количество возвращаемых задач.

        Возвращает:
            Список задач в dead letter queue.
        """
        pass

    @abstractmethod
    async def mark_dead_letter(
        self,
        task_id: uuid.UUID,
        reason: str,
    ) -> GenerationTask:
        """Помечает задачу как dead letter с указанием причины.

        Аргументы:
            task_id: UUID задачи.
            reason: Причина перемещения в dead letter queue.

        Возвращает:
            Обновлённую задачу.
        """
        pass
