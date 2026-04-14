import os
from datetime import UTC
from typing import Annotated

from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.infrastructure.database.models.user import UserModel
from src.infrastructure.database.session import get_session


async def api_key_header(
    x_api_key: str | None = None,
) -> str:
    """Зависимость FastAPI для извлечения API‑ключа из заголовка X‑API‑Key.
    
    В тестовом режиме (переменная окружения TESTING=true) проверка пропускается,
    возвращается переданный ключ или фиктивный тестовый ключ.
    
    Аргументы:
        x_api_key: Значение заголовка X‑API‑Key (извлекается автоматически FastAPI).
    
    Возвращает:
        API‑ключ в виде строки.
    
    Исключения:
        HTTPException: 401, если заголовок отсутствует и не включён тестовый режим.
    """
    # В тестовом режиме пропускаем проверку заголовка
    if os.getenv("TESTING") == "true":
        return x_api_key or "test-api-key-1234567890"
    if not x_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="X-API-Key header is required",
        )
    return x_api_key


async def get_current_user(
    api_key: str = Depends(api_key_header),
    session: AsyncSession = Depends(get_session),
) -> UserModel:
    """Зависимость FastAPI для получения текущего пользователя по API‑ключу.
    
    В тестовом режиме возвращает фиктивного пользователя с фиксированными данными.
    В обычном режиме ищет активного пользователя в базе данных по API‑ключу.
    
    Аргументы:
        api_key: API‑ключ, полученный из заголовка (зависимость от api_key_header).
        session: Сессия базы данных (зависимость от get_session).
    
    Возвращает:
        Модель пользователя UserModel.
    
    Исключения:
        HTTPException: 401, если API‑ключ отсутствует или недействителен.
    """
    # В тестовом режиме возвращаем фиктивного пользователя
    if os.getenv("TESTING") == "true":
        import uuid
        from datetime import datetime

        return UserModel(
            id=uuid.UUID("123e4567-e89b-12d3-a456-426614174000"),
            external_user_id="test-external-id",
            email="test@example.com",
            api_key=api_key or "test-api-key-1234567890",
            balance=1000,
            is_active=True,
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )

    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API key missing",
        )
    stmt = select(UserModel).where(
        UserModel.api_key == api_key,
        UserModel.is_active.is_(True),
    )
    result = await session.execute(stmt)
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key",
        )
    return user


CurrentUser = Annotated[UserModel, Depends(get_current_user)]
"""Тип‑аннотация для использования в эндпоинтах FastAPI.
   
   Пример:
       @app.get("/balance")
       async def get_balance(user: CurrentUser):
           ...
"""
