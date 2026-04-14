from pydantic_settings import BaseSettings, SettingsConfigDict


class RateLimitSettings(BaseSettings):
    """Настройки ограничения частоты запросов (rate limiting).

    Атрибуты:
        rate_limit: Строка ограничения в формате "количество/интервал" (например, "10/minute").
        block_duration: Длительность блокировки в секундах после превышения лимита.
        storage_url: URL хранилища для учёта запросов (по умолчанию in‑memory).
        exempt_paths: Список путей, исключённых из ограничений.
    """
    model_config = SettingsConfigDict(env_prefix="RATE_LIMIT_")

    # Rate limit: 10 requests per minute
    rate_limit: str = "10/minute"
    block_duration: int = 60  # seconds
    storage_url: str = "memory://"  # Use Redis in production: redis://localhost:6379/0
    exempt_paths: list = ["/health", "/metrics", "/docs", "/openapi.json"]


rate_limit_settings = RateLimitSettings()
