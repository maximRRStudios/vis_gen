import asyncio
import logging
import uuid

from src.application.use_cases.generate_content import ProcessGenerationTaskUseCase
from src.domain.entities.generation_task import TaskStatus
from src.domain.services.content_provider import ContentProvider
from src.infrastructure.database.session import get_session
from src.infrastructure.external_apis.provider_manager import provider_manager
from src.infrastructure.repositories.generation_task_repository_impl import (
    GenerationTaskRepositoryImpl,
)
from src.infrastructure.repositories.user_repository_impl import UserRepositoryImpl

logger = logging.getLogger(__name__)


class GenerationWorker:
    """Воркер для обработки задач генерации контента.

    Отвечает за периодический опрос базы данных на наличие ожидающих задач,
    их обработку с использованием use-case и обновление статусов.

    Атрибуты:
        content_provider: Провайдер контента для выполнения генерации.
        poll_interval: Интервал опроса в секундах.
        batch_size: Максимальное количество задач за одну итерацию.
        is_running: Флаг активности воркера.
    """
    def __init__(
        self,
        content_provider: ContentProvider = provider_manager,
        poll_interval: int = 10,
        batch_size: int = 10,
    ):
        """Инициализирует воркер.

        Аргументы:
            content_provider: Провайдер контента (по умолчанию глобальный менеджер).
            poll_interval: Интервал опроса в секундах (по умолчанию 10).
            batch_size: Размер батча для обработки (по умолчанию 10).
        """
        self.content_provider = content_provider
        self.poll_interval = poll_interval
        self.batch_size = batch_size
        self.is_running = False

    async def start(self):
        """Запускает воркер.

        Устанавливает флаг is_running и начинает бесконечный цикл,
        в котором периодически обрабатывает батчи задач.
        При ошибках логирует их, но не останавливает цикл.
        """
        self.is_running = True
        logger.info("Generation worker started")
        while self.is_running:
            try:
                await self.process_batch()
            except Exception as e:
                logger.error(f"Error in generation worker: {e}")
            await asyncio.sleep(self.poll_interval)

    async def stop(self):
        """Останавливает воркер.

        Сбрасывает флаг is_running, что приводит к завершению цикла
        в методе start при следующей итерации.
        """
        self.is_running = False
        logger.info("Generation worker stopped")

    async def process_batch(self):
        """Обрабатывает батч ожидающих задач.

        Получает из репозитория до batch_size задач со статусом PENDING,
        для каждой создаёт use-case ProcessGenerationTaskUseCase и выполняет его.
        В случае неудачи логирует ошибку и, если исчерпаны попытки повторения,
        помечает задачу как FAILED.
        """
        async for session in get_session():
            task_repo = GenerationTaskRepositoryImpl(session)
            user_repo = UserRepositoryImpl(session)

            # Get pending tasks
            pending_tasks = await task_repo.get_pending_tasks(limit=self.batch_size)
            if not pending_tasks:
                return

            logger.info(f"Processing {len(pending_tasks)} pending tasks")

            for task in pending_tasks:
                try:
                    use_case = ProcessGenerationTaskUseCase(
                        task_repo, user_repo, self.content_provider
                    )
                    await use_case.execute(task.id)
                    logger.info(f"Processed task {task.id}")
                except Exception as e:
                    logger.error(f"Failed to process task {task.id}: {e}")
                    # Mark as failed if retries exhausted
                    if not task.can_retry():
                        await task_repo.update_status(
                            task.id,
                            TaskStatus.FAILED,
                            error_message=str(e),
                        )

    async def process_single_task(self, task_id: uuid.UUID):
        """Обрабатывает одну задачу по её идентификатору.

        Аргументы:
            task_id: UUID задачи, которую нужно обработать.

        Используется для ручного запуска обработки конкретной задачи,
        например, через административный интерфейс.
        """
        async for session in get_session():
            task_repo = GenerationTaskRepositoryImpl(session)
            user_repo = UserRepositoryImpl(session)

            try:
                use_case = ProcessGenerationTaskUseCase(
                    task_repo, user_repo, self.content_provider
                )
                await use_case.execute(task_id)
            finally:
                # No need to close provider_manager
                pass


class TaskStatusPoller:
    """Пуллер статусов задач.

    Периодически опрашивает задачи, находящиеся в статусе PROCESSING,
    чтобы обновить их состояние на основе ответов внешних провайдеров.

    Атрибуты:
        poll_interval: Интервал опроса в секундах.
        is_running: Флаг активности пуллера.
    """
    def __init__(self, poll_interval: int = 30):
        """Инициализирует пуллер.

        Аргументы:
            poll_interval: Интервал опроса в секундах (по умолчанию 30).
        """
        self.poll_interval = poll_interval
        self.is_running = False

    async def start(self):
        """Запускает пуллер.

        Устанавливает флаг is_running и начинает бесконечный цикл опроса.
        """
        self.is_running = True
        logger.info("Task status poller started")
        while self.is_running:
            try:
                await self.poll_processing_tasks()
            except Exception as e:
                logger.error(f"Error in task status poller: {e}")
            await asyncio.sleep(self.poll_interval)

    async def stop(self):
        """Останавливает пуллер.

        Сбрасывает флаг is_running, что приводит к завершению цикла опроса.
        """
        self.is_running = False
        logger.info("Task status poller stopped")

    async def poll_processing_tasks(self):
        """Опрашивает задачи в статусе PROCESSING.

        В текущей реализации только логирует действие, так как функциональность
        опроса внешних провайдеров ещё не реализована (см. TODO в коде).
        """
        async for _ in get_session():
            # Get tasks that are processing but have provider task ID
            # TODO: Implement actual polling using provider_manager.execute_with_failover
            # For now, just log that polling is happening
            logger.debug("Task status poller running (not yet implemented)")
            # Example future implementation:
            # processing_tasks = await task_repo.get_processing_tasks()
            # for task in processing_tasks:
            #     result = await provider_manager.execute_with_failover(
            #         operation="get_task_status",
            #         task_id=task.provider_task_id,
            #     )
            #     if result.get("status") == "completed":
            #         task.mark_completed(result.get("output_url"))
            #         await task_repo.update(task)
