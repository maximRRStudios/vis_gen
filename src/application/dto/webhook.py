from pydantic import BaseModel, Field


class BalanceWebhookRequest(BaseModel):
    """Запрос вебхука для пополнения баланса пользователя.

    Атрибуты:
        external_user_id: Внешний идентификатор пользователя.
        amount: Сумма для добавления к балансу (должна быть больше нуля).
        payload: Дополнительные данные (опционально).
    """
    external_user_id: str = Field(..., description="Внешний идентификатор пользователя")
    amount: int = Field(..., gt=0, description="Сумма для добавления к балансу")
    payload: dict | None = Field(
        default_factory=dict, description="Дополнительные данные"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "external_user_id": "fd6ede7b-af96-4d52-8964-d4a4101297e2",
                "amount": 100,
                "payload": {},
            }
        }


class WebhookDeliveryResponse(BaseModel):
    """Ответ о доставке вебхука.

    Атрибуты:
        webhook_id: Идентификатор вебхука.
        status: Статус доставки (например, 'pending', 'delivered', 'failed').
        retry_count: Количество попыток повтора.
        next_retry_at: Время следующей попытки (опционально).
        delivered_at: Время успешной доставки (опционально).
    """
    webhook_id: str = Field(..., description="Идентификатор вебхука")
    status: str = Field(..., description="Статус доставки")
    retry_count: int = Field(..., ge=0, description="Количество попыток повтора")
    next_retry_at: str | None = Field(None, description="Время следующей попытки")
    delivered_at: str | None = Field(None, description="Время успешной доставки")


class WebhookRetryRequest(BaseModel):
    """Запрос на повторную отправку вебхука.

    Атрибуты:
        webhook_id: Идентификатор вебхука.
        force: Принудительный повтор, даже если превышено максимальное количество попыток.
    """
    webhook_id: str = Field(..., description="Идентификатор вебхука")
    force: bool = Field(False, description="Принудительный повтор")
