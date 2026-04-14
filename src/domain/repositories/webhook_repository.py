import uuid
from abc import ABC, abstractmethod
from datetime import datetime

from src.domain.entities.webhook_delivery import WebhookDelivery, WebhookStatus


class WebhookRepository(ABC):
    """Абстрактный репозиторий для работы с доставкой вебхуков.

    Определяет контракт для операций CRUD и специализированных запросов
    над сущностями WebhookDelivery.
    """
    @abstractmethod
    async def get_by_id(self, webhook_id: uuid.UUID) -> WebhookDelivery | None:
        """Получает запись о доставке вебхука по её идентификатору.

        Аргументы:
            webhook_id: UUID записи.

        Возвращает:
            Запись о вебхуке или None, если не найдена.
        """
        pass

    @abstractmethod
    async def get_by_external_user_id(
        self,
        external_user_id: str,
        limit: int = 100,
        offset: int = 0,
    ) -> list[WebhookDelivery]:
        """Получает список вебхуков, связанных с указанным внешним пользователем.

        Аргументы:
            external_user_id: Внешний идентификатор пользователя.
            limit: Максимальное количество возвращаемых записей.
            offset: Смещение для пагинации.

        Возвращает:
            Список записей о вебхуках.
        """
        pass

    @abstractmethod
    async def get_pending_retries(self, limit: int = 100) -> list[WebhookDelivery]:
        """Получает вебхуки, готовые к повторной попытке доставки.

        Возвращаются записи со статусом RETRYING, у которых next_retry_at
        уже наступил или отсутствует.

        Аргументы:
            limit: Максимальное количество возвращаемых записей.

        Возвращает:
            Список вебхуков, ожидающих повторной отправки.
        """
        pass

    @abstractmethod
    async def get_failed_webhooks(
        self,
        since: datetime,
        limit: int = 100,
    ) -> list[WebhookDelivery]:
        """Получает вебхуки, завершившиеся неудачей после указанной даты.

        Аргументы:
            since: Дата, начиная с которой искать неудачные вебхуки.
            limit: Максимальное количество возвращаемых записей.

        Возвращает:
            Список неудачных вебхуков.
        """
        pass

    @abstractmethod
    async def create(self, webhook: WebhookDelivery) -> WebhookDelivery:
        """Создаёт новую запись о доставке вебхука.

        Аргументы:
            webhook: Сущность вебхука для сохранения.

        Возвращает:
            Сохранённую запись (с заполненными полями, такими как id).
        """
        pass

    @abstractmethod
    async def update(self, webhook: WebhookDelivery) -> WebhookDelivery:
        """Обновляет существующую запись о вебхуке.

        Аргументы:
            webhook: Сущность вебхука с обновлёнными полями.

        Возвращает:
            Обновлённую запись.
        """
        pass

    @abstractmethod
    async def update_status(
        self,
        webhook_id: uuid.UUID,
        status: WebhookStatus,
        response_status: int | None = None,
        response_body: str | None = None,
    ) -> WebhookDelivery:
        """Обновляет статус вебхука и связанные поля ответа.

        Аргументы:
            webhook_id: UUID записи.
            status: Новый статус.
            response_status: HTTP‑статус ответа (если есть).
            response_body: Тело ответа (если есть).

        Возвращает:
            Обновлённую запись.
        """
        pass

    @abstractmethod
    async def delete(self, webhook_id: uuid.UUID) -> bool:
        """Удаляет запись о вебхуке по идентификатору.

        Аргументы:
            webhook_id: UUID записи.

        Возвращает:
            True, если удаление успешно, иначе False.
        """
        pass
