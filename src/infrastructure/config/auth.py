from pydantic_settings import BaseSettings, SettingsConfigDict


class AuthSettings(BaseSettings):
    """Настройки аутентификации и авторизации.

    Атрибуты:
        api_key_header: HTTP‑заголовок, в котором передаётся API‑ключ.
        api_key_length: Длина генерируемого API‑ключа (в символах).
        token_expire_minutes: Время жизни токена в минутах.
    """
    model_config = SettingsConfigDict(env_prefix="AUTH_")

    api_key_header: str = "X-API-Key"
    api_key_length: int = 32
    token_expire_minutes: int = 60


auth_settings = AuthSettings()
