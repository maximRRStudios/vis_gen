import uuid

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.entities.user import User
from src.domain.repositories.user_repository import UserRepository
from src.infrastructure.database.models.user import UserModel


class UserRepositoryImpl(UserRepository):
    """Реализация репозитория пользователей на основе SQLAlchemy."""

    def __init__(self, session: AsyncSession):
        """Инициализирует репозиторий с сессией базы данных.
        
        Аргументы:
            session: Асинхронная сессия SQLAlchemy.
        """
        self.session = session

    def _to_entity(self, model: UserModel) -> User:
        """Преобразует модель SQLAlchemy в сущность домена.
        
        Аргументы:
            model: Модель UserModel.
        
        Возвращает:
            Сущность User.
        """
        return User(
            id=model.id,
            external_user_id=model.external_user_id,
            email=model.email,
            api_key=model.api_key,
            balance=model.balance,
            created_at=model.created_at,
            updated_at=model.updated_at,
            is_active=model.is_active,
        )

    def _to_model(self, entity: User) -> UserModel:
        """Преобразует сущность домена в модель SQLAlchemy.
        
        Аргументы:
            entity: Сущность User.
        
        Возвращает:
            Модель UserModel.
        """
        return UserModel(
            id=entity.id,
            external_user_id=entity.external_user_id,
            email=entity.email,
            api_key=entity.api_key,
            balance=entity.balance,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            is_active=entity.is_active,
        )

    async def get_by_id(self, user_id: uuid.UUID) -> User | None:
        """Получает пользователя по его идентификатору.
        
        Аргументы:
            user_id: UUID пользователя.
        
        Возвращает:
            Сущность User или None, если пользователь не найден.
        """
        stmt = select(UserModel).where(UserModel.id == user_id)
        result = await self.session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def get_by_external_id(self, external_user_id: str) -> User | None:
        """Получает пользователя по внешнему идентификатору.
        
        Аргументы:
            external_user_id: Внешний идентификатор пользователя.
        
        Возвращает:
            Сущность User или None, если пользователь не найден.
        """
        stmt = select(UserModel).where(UserModel.external_user_id == external_user_id)
        result = await self.session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def get_by_api_key(self, api_key: str) -> User | None:
        """Получает активного пользователя по API‑ключу.
        
        Аргументы:
            api_key: API‑ключ пользователя.
        
        Возвращает:
            Сущность User или None, если пользователь не найден или неактивен.
        """
        stmt = select(UserModel).where(
            UserModel.api_key == api_key,
            UserModel.is_active.is_(True),
        )
        result = await self.session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def create(self, user: User) -> User:
        """Создаёт нового пользователя в базе данных.
        
        Аргументы:
            user: Сущность User для сохранения.
        
        Возвращает:
            Сохранённую сущность User с обновлёнными полями (например, id).
        """
        model = self._to_model(user)
        self.session.add(model)
        await self.session.flush()
        await self.session.refresh(model)
        return self._to_entity(model)

    async def update(self, user: User) -> User:
        """Обновляет существующего пользователя в базе данных.
        
        Аргументы:
            user: Сущность User с обновлёнными данными.
        
        Возвращает:
            Обновлённую сущность User.
        """
        model = self._to_model(user)
        # Merge вместо add, чтобы избежать дублирования первичного ключа
        merged = await self.session.merge(model)
        await self.session.flush()
        return self._to_entity(merged)

    async def delete(self, user_id: uuid.UUID) -> bool:
        """Удаляет пользователя по идентификатору.
        
        Аргументы:
            user_id: UUID пользователя.
        
        Возвращает:
            True, если пользователь был удалён, иначе False.
        """
        stmt = select(UserModel).where(UserModel.id == user_id)
        result = await self.session.execute(stmt)
        model = result.scalar_one_or_none()
        if model:
            await self.session.delete(model)
            await self.session.flush()
            return True
        return False

    async def update_balance(self, user_id: uuid.UUID, amount: int) -> User:
        """Обновляет баланс пользователя на указанную сумму.
        
        Аргументы:
            user_id: UUID пользователя.
            amount: Сумма изменения баланса (может быть отрицательной).
        
        Возвращает:
            Обновлённую сущность User.
        """
        stmt = (
            update(UserModel)
            .where(UserModel.id == user_id)
            .values(balance=UserModel.balance + amount)
            .returning(UserModel)
        )
        result = await self.session.execute(stmt)
        model = result.scalar_one()
        await self.session.flush()
        return self._to_entity(model)
