from pydantic_settings import BaseSettings, SettingsConfigDict


class MetricsSettings(BaseSettings):
    """Настройки метрик Prometheus.

    Атрибуты:
        enabled: Включить сбор метрик.
        port: Порт, на котором будет доступен эндпоинт /metrics.
        path: Путь к эндпоинту метрик.
        namespace: Пространство имён для метрик.
        subsystem: Подсистема для метрик.
    """
    model_config = SettingsConfigDict(env_prefix="METRICS_")

    enabled: bool = True
    port: int = 9090
    path: str = "/metrics"
    namespace: str = "vis_gen"
    subsystem: str = "api"


metrics_settings = MetricsSettings()
