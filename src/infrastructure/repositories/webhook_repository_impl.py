import uuid
from datetime import UTC, datetime

from sqlalchemy import and_, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.entities.webhook_delivery import WebhookDelivery, WebhookStatus
from src.domain.repositories.webhook_repository import WebhookRepository
from src.infrastructure.database.models.webhook_delivery import WebhookDeliveryModel


class WebhookRepositoryImpl(WebhookRepository):
    """Реализация репозитория вебхуков на основе SQLAlchemy."""

    def __init__(self, session: AsyncSession):
        """Инициализирует репозиторий с сессией базы данных.
        
        Аргументы:
            session: Асинхронная сессия SQLAlchemy.
        """
        self.session = session

    def _to_entity(self, model: WebhookDeliveryModel) -> WebhookDelivery:
        """Преобразует модель SQLAlchemy в сущность домена.
        
        Аргументы:
            model: Модель WebhookDeliveryModel.
        
        Возвращает:
            Сущность WebhookDelivery.
        """
        return WebhookDelivery(
            id=model.id,
            external_user_id=model.external_user_id,
            amount=model.amount,
            status=model.status,
            payload=model.payload,
            response_status=model.response_status,
            response_body=model.response_body,
            retry_count=model.retry_count,
            max_retries=model.max_retries,
            next_retry_at=model.next_retry_at,
            delivered_at=model.delivered_at,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )

    def _to_model(self, entity: WebhookDelivery) -> WebhookDeliveryModel:
        """Преобразует сущность домена в модель SQLAlchemy.
        
        Преобразует aware datetime в naive datetime для совместимости с PostgreSQL.
        
        Аргументы:
            entity: Сущность WebhookDelivery.
        
        Возвращает:
            Модель WebhookDeliveryModel.
        """
        # Convert aware datetime to naive datetime for PostgreSQL compatibility
        def to_naive(dt: datetime | None) -> datetime | None:
            if dt is None:
                return None
            if dt.tzinfo is not None:
                return dt.replace(tzinfo=None)
            return dt

        return WebhookDeliveryModel(
            id=entity.id,
            external_user_id=entity.external_user_id,
            amount=entity.amount,
            status=entity.status,
            payload=entity.payload,
            response_status=entity.response_status,
            response_body=entity.response_body,
            retry_count=entity.retry_count,
            max_retries=entity.max_retries,
            next_retry_at=to_naive(entity.next_retry_at),
            delivered_at=to_naive(entity.delivered_at),
            created_at=to_naive(entity.created_at),
            updated_at=to_naive(entity.updated_at),
        )

    async def get_by_id(self, webhook_id: uuid.UUID) -> WebhookDelivery | None:
        """Получает вебхук по его идентификатору.
        
        Аргументы:
            webhook_id: UUID вебхука.
        
        Возвращает:
            Сущность WebhookDelivery или None, если вебхук не найден.
        """
        stmt = select(WebhookDeliveryModel).where(WebhookDeliveryModel.id == webhook_id)
        result = await self.session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def get_by_external_user_id(
        self,
        external_user_id: str,
        limit: int = 100,
        offset: int = 0,
    ) -> list[WebhookDelivery]:
        """Получает список вебхуков по внешнему идентификатору пользователя с пагинацией.
        
        Аргументы:
            external_user_id: Внешний идентификатор пользователя.
            limit: Максимальное количество вебхуков (по умолчанию 100).
            offset: Смещение (по умолчанию 0).
        
        Возвращает:
            Список сущностей WebhookDelivery, отсортированных по дате создания (новые сначала).
        """
        stmt = (
            select(WebhookDeliveryModel)
            .where(WebhookDeliveryModel.external_user_id == external_user_id)
            .order_by(WebhookDeliveryModel.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        models = result.scalars().all()
        return [self._to_entity(model) for model in models]

    async def get_pending_retries(self, limit: int = 100) -> list[WebhookDelivery]:
        """Получает вебхуки со статусом RETRYING, готовые к повторной отправке.
        
        Аргументы:
            limit: Максимальное количество вебхуков (по умолчанию 100).
        
        Возвращает:
            Список сущностей WebhookDelivery, отсортированных по дате создания (старые сначала).
        """
        # Используем naive UTC datetime для сравнения с TIMESTAMP WITHOUT TIME ZONE
        current_utc = datetime.now(UTC).replace(tzinfo=None)
        stmt = (
            select(WebhookDeliveryModel)
            .where(
                and_(
                    WebhookDeliveryModel.status == WebhookStatus.RETRYING,
                    or_(
                        WebhookDeliveryModel.next_retry_at.is_(None),
                        WebhookDeliveryModel.next_retry_at <= current_utc,
                    ),
                )
            )
            .order_by(WebhookDeliveryModel.created_at.asc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        models = result.scalars().all()
        return [self._to_entity(model) for model in models]

    async def get_failed_webhooks(
        self,
        since: datetime,
        limit: int = 100,
    ) -> list[WebhookDelivery]:
        """Получает вебхуки со статусом FAILED, обновлённые после указанной даты.
        
        Аргументы:
            since: Дата, начиная с которой искать вебхуки.
            limit: Максимальное количество вебхуков (по умолчанию 100).
        
        Возвращает:
            Список сущностей WebhookDelivery, отсортированных по дате обновления (новые сначала).
        """
        stmt = (
            select(WebhookDeliveryModel)
            .where(
                and_(
                    WebhookDeliveryModel.status == WebhookStatus.FAILED,
                    WebhookDeliveryModel.updated_at >= since,
                )
            )
            .order_by(WebhookDeliveryModel.updated_at.desc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        models = result.scalars().all()
        return [self._to_entity(model) for model in models]

    async def create(self, webhook: WebhookDelivery) -> WebhookDelivery:
        """Создаёт новый вебхук в базе данных.
        
        Аргументы:
            webhook: Сущность WebhookDelivery для сохранения.
        
        Возвращает:
            Сохранённую сущность WebhookDelivery с обновлёнными полями (например, id).
        """
        model = self._to_model(webhook)
        self.session.add(model)
        await self.session.flush()
        await self.session.refresh(model)
        return self._to_entity(model)

    async def update(self, webhook: WebhookDelivery) -> WebhookDelivery:
        """Обновляет существующий вебхук в базе данных.
        
        Аргументы:
            webhook: Сущность WebhookDelivery с обновлёнными данными.
        
        Возвращает:
            Обновлённую сущность WebhookDelivery.
        """
        model = self._to_model(webhook)
        merged = await self.session.merge(model)
        await self.session.flush()
        return self._to_entity(merged)

    async def update_status(
        self,
        webhook_id: uuid.UUID,
        status: WebhookStatus,
        response_status: int | None = None,
        response_body: str | None = None,
    ) -> WebhookDelivery:
        """Обновляет статус вебхука и связанные поля.
        
        Аргументы:
            webhook_id: UUID вебхука.
            status: Новый статус вебхука.
            response_status: HTTP-статус ответа (опционально).
            response_body: Тело ответа (опционально).
        
        Возвращает:
            Обновлённую сущность WebhookDelivery.
        """
        stmt = (
            update(WebhookDeliveryModel)
            .where(WebhookDeliveryModel.id == webhook_id)
            .values(
                status=status,
                response_status=response_status,
                response_body=response_body,
                updated_at=datetime.now(UTC),
            )
            .returning(WebhookDeliveryModel)
        )
        result = await self.session.execute(stmt)
        model = result.scalar_one()
        await self.session.flush()
        return self._to_entity(model)

    async def delete(self, webhook_id: uuid.UUID) -> bool:
        """Удаляет вебхук по идентификатору.
        
        Аргументы:
            webhook_id: UUID вебхука.
        
        Возвращает:
            True, если вебхук был удалён, иначе False.
        """
        stmt = select(WebhookDeliveryModel).where(WebhookDeliveryModel.id == webhook_id)
        result = await self.session.execute(stmt)
        model = result.scalar_one_or_none()
        if model:
            await self.session.delete(model)
            await self.session.flush()
            return True
        return False
