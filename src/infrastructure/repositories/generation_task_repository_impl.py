import uuid
from datetime import UTC, datetime

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.entities.generation_task import (
    GenerationTask,
    GenerationType,
    TaskStatus,
)
from src.domain.repositories.generation_task_repository import GenerationTaskRepository
from src.infrastructure.database.models.generation_task import GenerationTaskModel


class GenerationTaskRepositoryImpl(GenerationTaskRepository):
    """Реализация репозитория задач генерации контента на основе SQLAlchemy."""

    def __init__(self, session: AsyncSession):
        """Инициализирует репозиторий с сессией базы данных.
        
        Аргументы:
            session: Асинхронная сессия SQLAlchemy.
        """
        self.session = session

    def _to_entity(self, model: GenerationTaskModel) -> GenerationTask:
        """Преобразует модель SQLAlchemy в сущность домена.
        
        Аргументы:
            model: Модель GenerationTaskModel.
        
        Возвращает:
            Сущность GenerationTask.
        """
        return GenerationTask(
            id=model.id,
            user_id=model.user_id,
            generation_type=GenerationType(model.generation_type.value),
            status=TaskStatus(model.status.value),
            prompt=model.prompt,
            input_image_url=model.input_image_url,
            output_url=model.output_url,
            cost=model.cost,
            provider=model.provider,
            provider_task_id=model.provider_task_id,
            task_metadata=model.task_metadata,
            error_message=model.error_message,
            retry_count=model.retry_count,
            max_retries=model.max_retries,
            dead_letter_reason=model.dead_letter_reason,
            dead_letter_at=model.dead_letter_at,
            created_at=model.created_at,
            updated_at=model.updated_at,
            completed_at=model.completed_at,
        )

    def _to_model(self, entity: GenerationTask) -> GenerationTaskModel:
        """Преобразует сущность домена в модель SQLAlchemy.
        
        Аргументы:
            entity: Сущность GenerationTask.
        
        Возвращает:
            Модель GenerationTaskModel.
        """
        return GenerationTaskModel(
            id=entity.id,
            user_id=entity.user_id,
            generation_type=entity.generation_type,
            status=entity.status,
            prompt=entity.prompt,
            input_image_url=entity.input_image_url,
            output_url=entity.output_url,
            cost=entity.cost,
            provider=entity.provider,
            provider_task_id=entity.provider_task_id,
            task_metadata=entity.task_metadata,
            error_message=entity.error_message,
            retry_count=entity.retry_count,
            max_retries=entity.max_retries,
            dead_letter_reason=entity.dead_letter_reason,
            dead_letter_at=entity.dead_letter_at,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            completed_at=entity.completed_at,
        )

    async def get_by_id(self, task_id: uuid.UUID) -> GenerationTask | None:
        """Получает задачу по её идентификатору.
        
        Аргументы:
            task_id: UUID задачи.
        
        Возвращает:
            Сущность GenerationTask или None, если задача не найдена.
        """
        stmt = select(GenerationTaskModel).where(GenerationTaskModel.id == task_id)
        result = await self.session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def get_by_provider_task_id(
        self, provider_task_id: str
    ) -> GenerationTask | None:
        """Получает задачу по идентификатору задачи у провайдера.
        
        Аргументы:
            provider_task_id: Идентификатор задачи, выданный провайдером.
        
        Возвращает:
            Сущность GenerationTask или None, если задача не найдена.
        """
        stmt = select(GenerationTaskModel).where(
            GenerationTaskModel.provider_task_id == provider_task_id
        )
        result = await self.session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def get_by_user_id(
        self,
        user_id: uuid.UUID,
        limit: int = 100,
        offset: int = 0,
    ) -> list[GenerationTask]:
        """Получает список задач пользователя с пагинацией.
        
        Аргументы:
            user_id: UUID пользователя.
            limit: Максимальное количество задач (по умолчанию 100).
            offset: Смещение (по умолчанию 0).
        
        Возвращает:
            Список сущностей GenerationTask, отсортированных по дате создания (новые сначала).
        """
        stmt = (
            select(GenerationTaskModel)
            .where(GenerationTaskModel.user_id == user_id)
            .order_by(GenerationTaskModel.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        models = result.scalars().all()
        return [self._to_entity(model) for model in models]

    async def get_pending_tasks(self, limit: int = 100) -> list[GenerationTask]:
        """Получает задачи в статусах CREATED или QUEUED для обработки.
        
        Аргументы:
            limit: Максимальное количество задач (по умолчанию 100).
        
        Возвращает:
            Список сущностей GenerationTask, отсортированных по дате создания (старые сначала).
        """
        stmt = (
            select(GenerationTaskModel)
            .where(
                GenerationTaskModel.status.in_([TaskStatus.CREATED, TaskStatus.QUEUED])
            )
            .order_by(GenerationTaskModel.created_at.asc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        models = result.scalars().all()
        return [self._to_entity(model) for model in models]

    async def create(self, task: GenerationTask) -> GenerationTask:
        """Создаёт новую задачу в базе данных.
        
        Аргументы:
            task: Сущность GenerationTask для сохранения.
        
        Возвращает:
            Сохранённую сущность GenerationTask с обновлёнными полями (например, id).
        """
        model = self._to_model(task)
        self.session.add(model)
        await self.session.flush()
        await self.session.refresh(model)
        return self._to_entity(model)

    async def update(self, task: GenerationTask) -> GenerationTask:
        """Обновляет существующую задачу в базе данных.
        
        Аргументы:
            task: Сущность GenerationTask с обновлёнными данными.
        
        Возвращает:
            Обновлённую сущность GenerationTask.
        """
        model = self._to_model(task)
        # Merge вместо add, чтобы избежать дублирования первичного ключа
        merged = await self.session.merge(model)
        await self.session.flush()
        return self._to_entity(merged)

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
            status: Новый статус задачи.
            output_url: URL результата генерации (опционально).
            error_message: Сообщение об ошибке (опционально).
        
        Возвращает:
            Обновлённую сущность GenerationTask.
        """
        stmt = (
            update(GenerationTaskModel)
            .where(GenerationTaskModel.id == task_id)
            .values(
                status=status,
                output_url=output_url,
                error_message=error_message,
                updated_at=datetime.now(UTC),
                completed_at=(
                    datetime.now(UTC) if status == TaskStatus.COMPLETED else None
                ),
            )
            .returning(GenerationTaskModel)
        )
        result = await self.session.execute(stmt)
        model = result.scalar_one()
        await self.session.flush()
        return self._to_entity(model)

    async def delete(self, task_id: uuid.UUID) -> bool:
        """Удаляет задачу по идентификатору.
        
        Аргументы:
            task_id: UUID задачи.
        
        Возвращает:
            True, если задача была удалена, иначе False.
        """
        stmt = delete(GenerationTaskModel).where(GenerationTaskModel.id == task_id)
        result = await self.session.execute(stmt)
        await self.session.flush()
        return result.rowcount > 0

    async def get_dead_letter_tasks(self, limit: int = 100) -> list[GenerationTask]:
        """Получает задачи со статусом DEAD_LETTER для мониторинга.
        
        Аргументы:
            limit: Максимальное количество задач (по умолчанию 100).
        
        Возвращает:
            Список сущностей GenerationTask, отсортированных по дате попадания в dead letter (новые сначала).
        """
        stmt = (
            select(GenerationTaskModel)
            .where(GenerationTaskModel.status == TaskStatus.DEAD_LETTER)
            .order_by(GenerationTaskModel.dead_letter_at.desc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        models = result.scalars().all()
        return [self._to_entity(model) for model in models]

    async def mark_dead_letter(
        self,
        task_id: uuid.UUID,
        reason: str,
    ) -> GenerationTask:
        """Помечает задачу как dead letter с указанием причины.
        
        Аргументы:
            task_id: UUID задачи.
            reason: Причина попадания в dead letter.
        
        Возвращает:
            Обновлённую сущность GenerationTask.
        """
        stmt = (
            update(GenerationTaskModel)
            .where(GenerationTaskModel.id == task_id)
            .values(
                status=TaskStatus.DEAD_LETTER,
                dead_letter_reason=reason,
                dead_letter_at=datetime.now(UTC),
                updated_at=datetime.now(UTC),
            )
            .returning(GenerationTaskModel)
        )
        result = await self.session.execute(stmt)
        model = result.scalar_one()
        await self.session.flush()
        return self._to_entity(model)
