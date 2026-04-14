from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from src.infrastructure.config.database import database_settings


class Base(DeclarativeBase):
    """Базовый класс для всех моделей SQLAlchemy.

    Наследует DeclarativeBase, предоставляя метаданные для создания таблиц.
    """
    pass


engine = create_async_engine(
    database_settings.url,
    echo=database_settings.echo,
    pool_size=database_settings.pool_size,
    max_overflow=database_settings.max_overflow,
)
"""Асинхронный движок SQLAlchemy для подключения к PostgreSQL."""

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)
"""Фабрика асинхронных сессий, настроенная с отключением expire_on_commit."""


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """Асинхронный генератор, предоставляющий сессию базы данных.

    Используется как dependency в FastAPI для внедрения сессии в обработчики.

    Yields:
        Асинхронная сессия SQLAlchemy.

    Пример:
        async for session in get_session():
            await session.execute(...)
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
