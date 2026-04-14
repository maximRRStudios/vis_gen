import logging
import logging.handlers
import sys
import time
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict
from starlette.middleware.base import BaseHTTPMiddleware


class LoggingSettings(BaseSettings):
    """Настройки логирования.

    Атрибуты:
        level: Уровень логирования (DEBUG, INFO, WARNING, ERROR, CRITICAL).
        json_format: Использовать JSON‑формат для логов (иначе plain text).
        log_dir: Директория для файлов логов.
        max_file_size: Максимальный размер файла лога в байтах.
        backup_count: Количество хранимых ротированных файлов.
        rotation: Стратегия ротации ('midnight' или 'size').
        console_enabled: Включить вывод в консоль.
        console_format: Формат строки для консольного вывода.
        sqlalchemy_level: Уровень логирования SQLAlchemy.
        httpx_level: Уровень логирования HTTPX.
        uvicorn_level: Уровень логирования Uvicorn.
    """
    model_config = SettingsConfigDict(env_prefix="LOGGING_")

    # Log levels
    level: str = "INFO"
    json_format: bool = False

    # File logging
    log_dir: str = "logs"
    max_file_size: int = 100 * 1024 * 1024  # 100 MB
    backup_count: int = 7  # Keep 7 days of logs
    rotation: str = "midnight"  # or "size"

    # Console logging
    console_enabled: bool = True
    console_format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

    # Specific loggers
    sqlalchemy_level: str = "WARNING"
    httpx_level: str = "WARNING"
    uvicorn_level: str = "INFO"


logging_settings = LoggingSettings()


def setup_logging():
    """Настраивает логирование с ротацией и структурированным форматом.

    Создаёт консольный и файловый обработчики, применяет настройки из
    logging_settings, настраивает уровни для специфичных логгеров.
    """
    log_dir = Path(logging_settings.log_dir)
    log_dir.mkdir(exist_ok=True)

    # Root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, logging_settings.level))

    # Remove existing handlers
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)

    # Console handler
    if logging_settings.console_enabled:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(getattr(logging, logging_settings.level))
        formatter = logging.Formatter(logging_settings.console_format)
        console_handler.setFormatter(formatter)
        root_logger.addHandler(console_handler)

    # File handler with rotation
    log_file = log_dir / "vis_gen.log"
    file_handler = logging.handlers.TimedRotatingFileHandler(
        filename=log_file,
        when=logging_settings.rotation,
        interval=1,
        backupCount=logging_settings.backup_count,
        encoding="utf-8",
    )
    file_handler.setLevel(getattr(logging, logging_settings.level))

    if logging_settings.json_format:
        from pythonjsonlogger import jsonlogger

        formatter = jsonlogger.JsonFormatter(
            "%(asctime)s %(name)s %(levelname)s %(message)s %(module)s %(funcName)s"
        )
    else:
        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(module)s:%(funcName)s:%(lineno)d - %(message)s"
        )

    file_handler.setFormatter(formatter)
    root_logger.addHandler(file_handler)

    # Configure specific loggers
    logging.getLogger("sqlalchemy.engine").setLevel(
        getattr(logging, logging_settings.sqlalchemy_level)
    )
    logging.getLogger("httpx").setLevel(getattr(logging, logging_settings.httpx_level))
    logging.getLogger("uvicorn").setLevel(
        getattr(logging, logging_settings.uvicorn_level)
    )
    logging.getLogger("uvicorn.access").setLevel(
        getattr(logging, logging_settings.uvicorn_level)
    )

    # Log startup message
    root_logger.info("Logging configured successfully")


def get_logger(name: str) -> logging.Logger:
    """Возвращает логгер с указанным именем.

    Аргументы:
        name: Имя логгера (обычно __name__ модуля).

    Возвращает:
        Экземпляр logging.Logger.
    """
    return logging.getLogger(name)


# Request logging middleware
class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Middleware для логирования HTTP‑запросов и ответов.

    Записывает начало и завершение каждого запроса, включая метод, URL,
    статус код, длительность обработки и информацию о клиенте.
    """
    async def dispatch(self, request, call_next):
        logger = get_logger("http")
        start_time = time.time()

        # Log request
        logger.info(
            "Request started",
            extra={
                "method": request.method,
                "url": str(request.url),
                "client": request.client.host if request.client else "unknown",
                "user_agent": request.headers.get("user-agent"),
            },
        )

        try:
            response = await call_next(request)
            duration = time.time() - start_time

            logger.info(
                "Request completed",
                extra={
                    "method": request.method,
                    "url": str(request.url),
                    "status_code": response.status_code,
                    "duration": duration,
                },
            )

            return response

        except Exception as e:
            duration = time.time() - start_time
            logger.error(
                "Request failed",
                extra={
                    "method": request.method,
                    "url": str(request.url),
                    "error": str(e),
                    "duration": duration,
                },
                exc_info=True,
            )
            raise


