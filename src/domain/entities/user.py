import uuid
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class User:
    """Сущность пользователя системы.

    Атрибуты:
        id: Уникальный идентификатор пользователя.
        external_user_id: Внешний идентификатор (например, из платежной системы).
        email: Электронная почта пользователя (опционально).
        api_key: API‑ключ для аутентификации.
        balance: Текущий баланс в условных единицах.
        created_at: Дата и время создания записи.
        updated_at: Дата и время последнего обновления.
        is_active: Флаг активности пользователя.
    """
    id: uuid.UUID = field(default_factory=uuid.uuid4)
    external_user_id: str = field(default="")
    email: str | None = field(default=None)
    api_key: str = field(default="")
    balance: int = field(default=0)
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    is_active: bool = field(default=True)

    def has_sufficient_balance(self, amount: int) -> bool:
        """Проверяет, достаточно ли средств на балансе.

        Аргументы:
            amount: Требуемая сумма.

        Возвращает:
            True, если баланс >= amount, иначе False.
        """
        return self.balance >= amount

    def deduct_balance(self, amount: int) -> None:
        """Списывает указанную сумму с баланса.

        Аргументы:
            amount: Сумма для списания.

        Исключения:
            ValueError: Если средств недостаточно.
        """
        if not self.has_sufficient_balance(amount):
            raise ValueError("Insufficient balance")
        self.balance -= amount
        self.updated_at = datetime.utcnow()

    def add_balance(self, amount: int) -> None:
        """Пополняет баланс на указанную сумму.

        Аргументы:
            amount: Сумма для пополнения (должна быть положительной).

        Исключения:
            ValueError: Если amount <= 0.
        """
        if amount <= 0:
            raise ValueError("Amount must be positive")
        self.balance += amount
        self.updated_at = datetime.utcnow()
