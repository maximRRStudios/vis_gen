import os

from fastapi import HTTPException, Request, status
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.infrastructure.config.auth import auth_settings
from src.infrastructure.database.models.user import UserModel
from src.infrastructure.database.session import get_session


class ApiKeyBearer(HTTPBearer):
    """Схема аутентификации Bearer для API‑ключа.
    
    Наследует от HTTPBearer и проверяет, что схема равна "Bearer",
    затем передаёт credentials в функцию authenticate_user.
    """

    def __init__(self, auto_error: bool = True):
        """Инициализирует схему Bearer.
        
        Аргументы:
            auto_error: Автоматически вызывать ошибку при отсутствии учётных данных.
        """
        super().__init__(auto_error=auto_error, scheme_name="API Key")

    async def __call__(self, request: Request) -> UserModel | None:
        """Извлекает и проверяет API‑ключ из заголовка Authorization.
        
        Аргументы:
            request: HTTP‑запрос FastAPI.
        
        Возвращает:
            Модель пользователя UserModel, если аутентификация успешна, иначе None.
        
        Исключения:
            HTTPException: 403, если схема не Bearer.
            HTTPException: 401, если API‑ключ недействителен.
        """
        credentials: HTTPAuthorizationCredentials = await super().__call__(request)
        if not credentials:
            return None
        if credentials.scheme != "Bearer":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Invalid authentication scheme",
            )
        api_key = credentials.credentials
        return await authenticate_user(api_key)


async def authenticate_user(api_key: str) -> UserModel:
    """Аутентифицирует пользователя по API‑ключу.
    
    Аргументы:
        api_key: API‑ключ из заголовка Authorization.
    
    Возвращает:
        Модель пользователя UserModel.
    
    Исключения:
        HTTPException: 401, если ключ недействителен или пользователь неактивен.
    """
    async for session in get_session():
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


async def get_current_user(
    request: Request,
    session: AsyncSession,
) -> UserModel:
    """Получает текущего пользователя из заголовка API‑ключа (альтернативная реализация).
    
    Аргументы:
        request: HTTP‑запрос FastAPI.
        session: Сессия базы данных.
    
    Возвращает:
        Модель пользователя UserModel.
    
    Исключения:
        HTTPException: 401, если API‑ключ отсутствует или недействителен.
    """
    api_key = request.headers.get(auth_settings.api_key_header)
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


class AuthenticationMiddleware:
    """Middleware для аутентификации по API ключу."""

    def __init__(self, app):
        self.app = app
        self.excluded_paths = {
            "/",
            "/health",
            "/metrics",
            "/docs",
            "/openapi.json",
            "/favicon.ico",
            "/redoc",
        }

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # В тестовом режиме пропускаем аутентификацию
        if os.getenv("TESTING") == "true":
            await self.app(scope, receive, send)
            return

        request = Request(scope, receive)
        path = request.url.path

        # Пропускаем исключённые пути
        if path in self.excluded_paths or path.startswith(
            ("/docs", "/openapi.json", "/redoc")
        ):
            await self.app(scope, receive, send)
            return

        # Получаем API ключ из заголовка
        api_key = request.headers.get(auth_settings.api_key_header)
        if not api_key:
            response = JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content={"detail": "API key missing"},
            )
            await response(scope, receive, send)
            return

        # Проверяем ключ
        try:
            user = await authenticate_user(api_key)
            # Добавляем пользователя в scope, чтобы использовать в эндпоинтах
            scope["user"] = user
        except HTTPException as e:
            response = JSONResponse(
                status_code=e.status_code,
                content={"detail": e.detail},
            )
            await response(scope, receive, send)
            return

        await self.app(scope, receive, send)
