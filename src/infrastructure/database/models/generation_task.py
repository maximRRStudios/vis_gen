import uuid
from datetime import UTC, datetime

from sqlalchemy import JSON, DateTime, Enum, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.domain.entities.generation_task import GenerationType, TaskStatus
from src.infrastructure.database.session import Base


class GenerationTaskModel(Base):
    """Модель SQLAlchemy для таблицы generation_tasks.

    Соответствует сущности GenerationTask из доменного слоя.

    Атрибуты:
        id: Уникальный идентификатор задачи.
        user_id: Внешний ключ на пользователя.
        generation_type: Тип генерации (из перечисления GenerationType).
        status: Текущий статус задачи (из перечисления TaskStatus).
        prompt: Текстовый промпт для генерации.
        input_image_url: URL исходного изображения (для image-to-image/video).
        output_url: URL результата генерации.
        cost: Стоимость выполнения задачи в условных единицах.
        provider: Имя провайдера, выполнившего задачу.
        provider_task_id: Идентификатор задачи у провайдера.
        task_metadata: Дополнительные метаданные в формате JSON.
        error_message: Сообщение об ошибке (если задача завершилась неудачей).
        retry_count: Количество выполненных повторных попыток.
        max_retries: Максимальное допустимое количество попыток.
        dead_letter_reason: Причина перемещения в dead letter queue.
        dead_letter_at: Время перемещения в dead letter queue.
        created_at: Время создания записи.
        updated_at: Время последнего обновления записи.
        completed_at: Время успешного завершения задачи.
        user: Связь с моделью пользователя (UserModel).
    """
    __tablename__ = "generation_tasks"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True
    )
    generation_type: Mapped[GenerationType] = mapped_column(
        Enum(GenerationType), nullable=False
    )
    status: Mapped[TaskStatus] = mapped_column(
        Enum(TaskStatus), default=TaskStatus.CREATED, nullable=False, index=True
    )
    prompt: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    input_image_url: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    output_url: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    cost: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    provider: Mapped[str] = mapped_column(String(100), default="fal.ai", nullable=False)
    provider_task_id: Mapped[str | None] = mapped_column(
        String(255), nullable=True, index=True
    )
    task_metadata: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    error_message: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_retries: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    dead_letter_reason: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    dead_letter_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(UTC), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # Relationship
    user: Mapped["UserModel"] = relationship(  # noqa: F821
        "UserModel", back_populates="generation_tasks"
    )
