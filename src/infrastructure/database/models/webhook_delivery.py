import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, Enum, Integer, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from src.domain.entities.webhook_delivery import WebhookStatus
from src.infrastructure.database.session import Base


class WebhookDeliveryModel(Base):
    """Модель SQLAlchemy для таблицы webhook_deliveries.

    Соответствует сущности WebhookDelivery из доменного слоя.

    Атрибуты:
        id: Уникальный идентификатор записи.
        external_user_id: Внешний идентификатор пользователя.
        amount: Сумма, связанная с вебхуком.
        status: Текущий статус доставки (из перечисления WebhookStatus).
        payload: Дополнительные данные вебхука в формате JSON.
        response_status: HTTP‑статус ответа от внешнего сервиса.
        response_body: Тело ответа от внешнего сервиса.
        retry_count: Количество уже выполненных попыток.
        max_retries: Максимальное допустимое количество попыток.
        next_retry_at: Время следующей попытки (если статус RETRYING).
        delivered_at: Время успешной доставки.
        created_at: Время создания записи.
        updated_at: Время последнего обновления записи.
    """
    __tablename__ = "webhook_deliveries"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    external_user_id: Mapped[str] = mapped_column(
        String(255), nullable=False, index=True
    )
    amount: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[WebhookStatus] = mapped_column(
        Enum(WebhookStatus), default=WebhookStatus.PENDING, nullable=False, index=True
    )
    payload: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    response_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    response_body: Mapped[str | None] = mapped_column(String(5000), nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_retries: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    next_retry_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )
