import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.infrastructure.database.session import Base


class UserModel(Base):
    """Модель SQLAlchemy для таблицы users.

    Соответствует сущности User из доменного слоя.

    Атрибуты:
        id: Уникальный идентификатор пользователя.
        external_user_id: Внешний идентификатор пользователя (уникальный).
        email: Электронная почта пользователя (уникальная, опционально).
        api_key: API‑ключ для аутентификации (уникальный).
        balance: Текущий баланс в условных единицах.
        created_at: Время создания записи.
        updated_at: Время последнего обновления записи.
        is_active: Флаг активности пользователя.
        generation_tasks: Связь с задачами генерации, принадлежащими пользователю.
    """
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    external_user_id: Mapped[str] = mapped_column(
        String(255), unique=True, nullable=False
    )
    email: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    api_key: Mapped[str] = mapped_column(
        String(255), unique=True, nullable=False, index=True
    )
    balance: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    generation_tasks: Mapped[list["GenerationTaskModel"]] = relationship(  # noqa: F821
        "GenerationTaskModel", back_populates="user", cascade="all, delete-orphan"
    )
