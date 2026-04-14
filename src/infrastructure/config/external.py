from pydantic_settings import BaseSettings, SettingsConfigDict


class ExternalAPISettings(BaseSettings):
    """Настройки внешних API и провайдеров.

    Атрибуты:
        fal_api_key: API‑ключ для Fal.ai.
        fal_api_url: Базовый URL API Fal.ai.
        fal_timeout: Таймаут запросов к Fal.ai в секундах.
        fal_max_retries: Максимальное количество повторных попыток при ошибках.

        payment_webhook_url: URL для отправки вебхуков о пополнении баланса.
        payment_webhook_secret: Секрет для подписи вебхуков.

        providers: Список имён провайдеров для отказоустойчивости.
        provider_switch_threshold: Количество неудач перед переключением на резервный провайдер.
        provider_switch_cooldown: Время в секундах, в течение которого провайдер считается недоступным.
    """
    model_config = SettingsConfigDict(env_prefix="EXTERNAL_")

    # Fal.ai
    fal_api_key: str = ""
    fal_api_url: str = "https://api.fal.ai"
    fal_timeout: int = 30
    fal_max_retries: int = 3

    # Payment webhook
    payment_webhook_url: str = ""
    payment_webhook_secret: str = ""

    # Provider fallback
    providers: list[str] = ["fal.ai", "fal.ai.backup"]
    provider_switch_threshold: int = 5  # failures before switching
    provider_switch_cooldown: int = 300  # seconds


external_api_settings = ExternalAPISettings()
