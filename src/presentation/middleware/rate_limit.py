import os

from fastapi import HTTPException, Request, status
from fastapi.responses import JSONResponse
from limits import parse, storage, strategies
from starlette.middleware.base import BaseHTTPMiddleware

from src.infrastructure.config.rate_limit import rate_limit_settings


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Middleware для ограничения частоты запросов (rate limiting).
    
    Использует стратегию Fixed Window и хранилище в памяти.
    Идентификатор клиента определяется по API‑ключу или IP‑адресу.
    """

    def __init__(self, app):
        """Инициализирует middleware с настройками из конфигурации.
        
        Аргументы:
            app: ASGI‑приложение (FastAPI).
        """
        super().__init__(app)
        self.memory_storage = storage.MemoryStorage()
        self.rate_limiter = strategies.FixedWindowRateLimiter(self.memory_storage)
        self.limit = parse(rate_limit_settings.rate_limit)
        self.block_duration = rate_limit_settings.block_duration

    async def dispatch(self, request: Request, call_next):
        """Обрабатывает каждый входящий HTTP‑запрос, применяя ограничение частоты.
        
        Аргументы:
            request: Входящий HTTP‑запрос.
            call_next: Функция для вызова следующего middleware/обработчика.
        
        Возвращает:
            HTTP‑ответ.
        
        Исключения:
            HTTPException: 429, если превышен лимит запросов.
        """
        # Пропускаем ограничение в тестовом режиме
        if os.getenv("TESTING") == "true":
            return await call_next(request)

        # Пропускаем ограничение для определённых путей
        excluded_paths = {
            "/",
            "/health",
            "/metrics",
            "/docs",
            "/openapi.json",
            "/favicon.ico",
            "/redoc",
        }
        if request.url.path in excluded_paths or request.url.path.startswith(
            ("/docs", "/openapi.json", "/redoc")
        ):
            return await call_next(request)

        # Получаем идентификатор клиента (API‑ключ или IP)
        client_id = self._get_client_identifier(request)
        if not client_id:
            return await call_next(request)

        # Проверяем, заблокирован ли клиент
        if await self._is_blocked(client_id):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Rate limit exceeded. Blocked for {self.block_duration} seconds.",
                headers={"Retry-After": str(self.block_duration)},
            )

        # Проверяем лимит запросов
        if not self.rate_limiter.hit(self.limit, client_id):
            # Блокируем клиента
            await self._block_client(client_id)
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Rate limit exceeded. Blocked for {self.block_duration} seconds.",
                headers={"Retry-After": str(self.block_duration)},
            )

        # Добавляем заголовки с информацией о лимитах
        response = await call_next(request)
        self._add_rate_limit_headers(response, client_id)
        return response

    def _get_client_identifier(self, request: Request) -> str | None:
        """Определяет идентификатор клиента для учёта запросов.
        
        Предпочитает API‑ключ (заголовок X‑API‑Key), иначе использует IP‑адрес.
        
        Аргументы:
            request: HTTP‑запрос.
        
        Возвращает:
            Строковый идентификатор вида "api_key:..." или "ip:...", либо None.
        """
        # Предпочитаем API‑ключ для аутентифицированных пользователей
        api_key = request.headers.get("X-API-Key")
        if api_key:
            return f"api_key:{api_key}"

        # Запасной вариант — IP‑адрес
        client_host = request.client.host if request.client else "unknown"
        return f"ip:{client_host}"

    async def _is_blocked(self, client_id: str) -> bool:
        """Проверяет, заблокирован ли клиент за превышение лимита.
        
        Упрощённая реализация (всегда возвращает False). В продакшене следует
        использовать Redis с TTL.
        
        Аргументы:
            client_id: Идентификатор клиента.
        
        Возвращает:
            True, если клиент заблокирован, иначе False.
        """
        # Проверяем Redis или хранилище в памяти на статус блокировки
        # Упрощённая реализация
        # В продакшене используем Redis с expiry
        return False

    async def _block_client(self, client_id: str):
        """Блокирует клиента на заданное время (block_duration).
        
        Упрощённая реализация (ничего не делает). В продакшене следует
        использовать Redis.setex(block_key, self.block_duration, "1").
        
        Аргументы:
            client_id: Идентификатор клиента.
        """
        # Сохраняем статус блокировки с expiry
        # В продакшене используем Redis.setex(block_key, self.block_duration, "1")
        pass

    def _add_rate_limit_headers(self, response: JSONResponse, client_id: str):
        """Добавляет в ответ заголовки с информацией о лимитах.
        
        Аргументы:
            response: HTTP‑ответ.
            client_id: Идентификатор клиента.
        """
        remaining = self.rate_limiter.get_window_stats(self.limit, client_id)
        if remaining:
            response.headers["X-RateLimit-Limit"] = str(self.limit.amount)
            response.headers["X-RateLimit-Remaining"] = str(remaining[1])
            response.headers["X-RateLimit-Reset"] = str(remaining[0])


