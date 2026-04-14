from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseSettings):
    """Настройки подключения к базе данных PostgreSQL.

    Атрибуты:
        host: Хост базы данных.
        port: Порт базы данных.
        name: Имя базы данных.
        user: Имя пользователя.
        password: Пароль пользователя.
        pool_size: Размер пула соединений.
        max_overflow: Максимальное количество соединений сверх pool_size.
        echo: Логировать SQL‑запросы (для отладки).
    """
    model_config = SettingsConfigDict(env_prefix="DB_")

    host: str = "localhost"
    port: int = 5432
    name: str = "vis_gen"
    user: str = "postgres"
    password: str = "postgres"
    pool_size: int = 20
    max_overflow: int = 10
    echo: bool = False

    @property
    def url(self) -> str:
        """Возвращает URL для асинхронного подключения через asyncpg."""
        return f"postgresql+asyncpg://{self.user}:{self.password}@{self.host}:{self.port}/{self.name}"

    @property
    def sync_url(self) -> str:
        """Возвращает URL для синхронного подключения (используется Alembic)."""
        return f"postgresql+asyncpg://{self.user}:{self.password}@{self.host}:{self.port}/{self.name}"


database_settings = DatabaseSettings()
