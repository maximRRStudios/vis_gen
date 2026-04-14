import uuid
from abc import ABC, abstractmethod

from src.domain.entities.user import User


class UserRepository(ABC):
    """Абстрактный репозиторий для работы с пользователями.

    Определяет контракт для операций CRUD и специализированных запросов
    над сущностями User.
    """
    @abstractmethod
    async def get_by_id(self, user_id: uuid.UUID) -> User | None:
        """Получает пользователя по его идентификатору.

        Аргументы:
            user_id: UUID пользователя.

        Возвращает:
            Пользователя или None, если не найден.
        """
        pass

    @abstractmethod
    async def get_by_external_id(self, external_user_id: str) -> User | None:
        """Получает пользователя по внешнему идентификатору.

        Аргументы:
            external_user_id: Внешний идентификатор (например, из платежной системы).

        Возвращает:
            Пользователя или None, если не найден.
        """
        pass

    @abstractmethod
    async def get_by_api_key(self, api_key: str) -> User | None:
        """Получает пользователя по API‑ключу.

        Аргументы:
            api_key: API‑ключ пользователя.

        Возвращает:
            Пользователя или None, если не найден.
        """
        pass

    @abstractmethod
    async def create(self, user: User) -> User:
        """Создаёт нового пользователя.

        Аргументы:
            user: Сущность пользователя для сохранения.

        Возвращает:
            Сохранённого пользователя (с заполненными полями, такими как id).
        """
        pass

    @abstractmethod
    async def update(self, user: User) -> User:
        """Обновляет существующего пользователя.

        Аргументы:
            user: Сущность пользователя с обновлёнными полями.

        Возвращает:
            Обновлённого пользователя.
        """
        pass

    @abstractmethod
    async def delete(self, user_id: uuid.UUID) -> bool:
        """Удаляет пользователя по идентификатору.

        Аргументы:
            user_id: UUID пользователя.

        Возвращает:
            True, если удаление успешно, иначе False.
        """
        pass

    @abstractmethod
    async def update_balance(self, user_id: uuid.UUID, amount: int) -> User:
        """Обновляет баланс пользователя на указанную сумму.

        Аргументы:
            user_id: UUID пользователя.
            amount: Изменение баланса (может быть отрицательным для списания).

        Возвращает:
            Обновлённого пользователя.
        """
        pass
