import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any


class WebhookStatus(Enum):
    """Статусы доставки вебхука.

    Значения:
        PENDING: Ожидает отправки.
        DELIVERED: Успешно доставлен.
        FAILED: Окончательно не доставлен после всех попыток.
        RETRYING: Ожидает повторной попытки.
    """
    PENDING = "pending"
    DELIVERED = "delivered"
    FAILED = "failed"
    RETRYING = "retrying"


@dataclass
class WebhookDelivery:
    """Сущность доставки вебхука.

    Атрибуты:
        id: Уникальный идентификатор записи.
        external_user_id: Внешний идентификатор пользователя.
        amount: Сумма, связанная с вебхуком.
        status: Текущий статус доставки.
        payload: Дополнительные данные вебхука.
        response_status: HTTP‑статус ответа от внешнего сервиса.
        response_body: Тело ответа от внешнего сервиса.
        retry_count: Количество уже выполненных попыток.
        max_retries: Максимальное допустимое количество попыток.
        next_retry_at: Время следующей попытки (если статус RETRYING).
        delivered_at: Время успешной доставки.
        created_at: Дата и время создания записи.
        updated_at: Дата и время последнего обновления.
    """
    id: uuid.UUID = field(default_factory=uuid.uuid4)
    external_user_id: str = field(default="")
    amount: int = field(default=0)
    status: WebhookStatus = field(default=WebhookStatus.PENDING)
    payload: dict[str, Any] = field(default_factory=dict)
    response_status: int | None = field(default=None)
    response_body: str | None = field(default=None)
    retry_count: int = field(default=0)
    max_retries: int = field(default=5)
    next_retry_at: datetime | None = field(default=None)
    delivered_at: datetime | None = field(default=None)
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)

    def mark_delivered(self, response_status: int, response_body: str) -> None:
        """Помечает вебхук как успешно доставленный.

        Аргументы:
            response_status: HTTP‑статус ответа.
            response_body: Тело ответа.
        """
        self.status = WebhookStatus.DELIVERED
        self.response_status = response_status
        self.response_body = response_body
        self.delivered_at = datetime.utcnow()
        self.updated_at = datetime.utcnow()

    def mark_failed(
        self, response_status: int | None, response_body: str | None
    ) -> None:
        """Помечает вебхук как окончательно неудачный.

        Аргументы:
            response_status: HTTP‑статус ответа (если был).
            response_body: Тело ответа (если было).
        """
        self.status = WebhookStatus.FAILED
        self.response_status = response_status
        self.response_body = response_body
        self.updated_at = datetime.utcnow()

    def mark_retrying(self, next_retry_at: datetime) -> None:
        """Помечает вебхук как ожидающий повторной попытки.

        Аргументы:
            next_retry_at: Время следующей попытки.
        """
        self.status = WebhookStatus.RETRYING
        self.next_retry_at = next_retry_at
        self.retry_count += 1
        self.updated_at = datetime.utcnow()

    def can_retry(self) -> bool:
        """Проверяет, возможна ли ещё одна попытка доставки.

        Возвращает:
            True, если retry_count < max_retries, иначе False.
        """
        return self.retry_count < self.max_retries
