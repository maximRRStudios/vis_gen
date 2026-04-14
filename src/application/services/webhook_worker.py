import asyncio
import logging

from src.application.use_cases.process_webhook import RetryFailedWebhooksUseCase
from src.infrastructure.database.session import get_session
from src.infrastructure.repositories.webhook_repository_impl import (
    WebhookRepositoryImpl,
)

logger = logging.getLogger(__name__)


class WebhookWorker:
    """Воркер для повторной отправки неудачных вебхуков.

    Периодически опрашивает базу данных на наличие вебхуков со статусом FAILED
    и пытается отправить их заново, используя соответствующий use-case.

    Атрибуты:
        poll_interval: Интервал опроса в секундах.
        batch_size: Максимальное количество вебхуков за одну итерацию.
        is_running: Флаг активности воркера.
    """
    def __init__(
        self,
        poll_interval: int = 30,
        batch_size: int = 50,
    ):
        """Инициализирует воркер.

        Аргументы:
            poll_interval: Интервал опроса в секундах (по умолчанию 30).
            batch_size: Размер батча для обработки (по умолчанию 50).
        """
        self.poll_interval = poll_interval
        self.batch_size = batch_size
        self.is_running = False

    async def start(self) -> None:
        """Запускает воркер.

        Устанавливает флаг is_running и начинает бесконечный цикл,
        в котором периодически обрабатывает батчи неудачных вебхуков.
        При ошибках логирует их с полным стектрейсом, но не останавливает цикл.
        """
        self.is_running = True
        logger.info("Webhook worker started")
        while self.is_running:
            try:
                await self.process_batch()
            except Exception as e:
                logger.error(f"Error in webhook worker: {e}", exc_info=True)
            await asyncio.sleep(self.poll_interval)

    async def stop(self) -> None:
        """Останавливает воркер.

        Сбрасывает флаг is_running, что приводит к завершению цикла
        в методе start при следующей итерации.
        """
        self.is_running = False
        logger.info("Webhook worker stopped")

    async def process_batch(self) -> None:
        """Обрабатывает батч неудачных вебхуков.

        Для каждой сессии базы данных создаёт репозиторий и use-case,
        выполняет повторную отправку до batch_size вебхуков и логирует
        количество обработанных.
        """
        async for session in get_session():
            webhook_repo = WebhookRepositoryImpl(session)
            use_case = RetryFailedWebhooksUseCase(webhook_repo)
            processed = await use_case.execute(self.batch_size)
            if processed > 0:
                logger.info(f"Processed {processed} webhook retries")
            # No need to close session explicitly, get_session context manager handles it

    async def run_once(self) -> int:
        """Выполняет однократную обработку батча.

        Используется для тестирования или ручного запуска без запуска
        бесконечного цикла воркера.

        Возвращает:
            Количество обработанных вебхуков.
        """
        async for session in get_session():
            webhook_repo = WebhookRepositoryImpl(session)
            use_case = RetryFailedWebhooksUseCase(webhook_repo)
            return await use_case.execute(self.batch_size)
        return 0
