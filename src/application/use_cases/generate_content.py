import logging
import uuid
from dataclasses import dataclass

from src.domain.entities.generation_task import (
    GenerationTask,
    GenerationType,
    TaskStatus,
)
from src.domain.repositories.generation_task_repository import GenerationTaskRepository
from src.domain.repositories.user_repository import UserRepository
from src.domain.services.content_provider import ContentProvider
from src.shared.exceptions import (
    GenerationTaskNotFoundError,
    InsufficientBalanceError,
    UserNotFoundError,
)

logger = logging.getLogger(__name__)


@dataclass
class GenerateContentRequest:
    """Запрос на генерацию контента.

    Атрибуты:
        user_id: UUID пользователя, инициирующего генерацию.
        generation_type: Тип генерации (изображение/видео, из промпта/изображения).
        prompt: Текстовый промпт для генерации.
        input_image_url: URL исходного изображения (опционально, для image_from_image или video_from_image).
    """
    user_id: uuid.UUID
    generation_type: GenerationType
    prompt: str
    input_image_url: str | None = None


@dataclass
class GenerateContentResponse:
    """Ответ на запрос генерации контента.

    Атрибуты:
        task_id: UUID созданной задачи генерации.
        status: Текущий статус задачи.
        estimated_cost: Предварительная стоимость в токенах.
        provider_task_id: Идентификатор задачи у внешнего провайдера (опционально).
    """
    task_id: uuid.UUID
    status: TaskStatus
    estimated_cost: int
    provider_task_id: str | None = None


class GenerateContentUseCase:
    """Use-case для инициирования генерации контента.

    Отвечает за создание задачи генерации, проверку баланса пользователя,
    резервирование средств и постановку задачи в очередь на обработку.
    """
    def __init__(
        self,
        task_repository: GenerationTaskRepository,
        user_repository: UserRepository,
        provider_manager: ContentProvider,
    ):
        """Инициализирует use-case.

        Аргументы:
            task_repository: Репозиторий для работы с задачами генерации.
            user_repository: Репозиторий для работы с пользователями.
            provider_manager: Менеджер внешних провайдеров контента.
        """
        self.task_repository = task_repository
        self.user_repository = user_repository
        self.provider_manager = provider_manager

    async def execute(self, request: GenerateContentRequest) -> GenerateContentResponse:
        """Выполняет use-case генерации контента.

        Шаги:
            1. Проверяет существование пользователя и достаточность баланса.
            2. Оценивает стоимость генерации через провайдера.
            3. Создает задачу генерации.
            4. Резервирует средства у пользователя.
            5. Ставит задачу в очередь на обработку.

        Аргументы:
            request: Запрос на генерацию контента.

        Возвращает:
            Ответ с идентификатором задачи, статусом и предварительной стоимостью.

        Исключения:
            UserNotFoundError: Пользователь не найден.
            InsufficientBalanceError: Недостаточно средств.
        """
        # 1. Validate user and balance
        user = await self.user_repository.get_by_id(request.user_id)
        if not user:
            raise UserNotFoundError(f"User with id {request.user_id} not found")

        # 2. Estimate cost using provider manager
        result = await self.provider_manager.execute_with_failover(
            operation="estimate_cost",
            generation_type=request.generation_type,
        )
        estimated_cost = result["cost"]
        if not user.has_sufficient_balance(estimated_cost):
            raise InsufficientBalanceError(
                f"Insufficient balance: user has {user.balance}, required {estimated_cost}"
            )

        # 3. Create task entity
        task = GenerationTask(
            user_id=request.user_id,
            generation_type=request.generation_type,
            prompt=request.prompt,
            input_image_url=request.input_image_url,
            cost=estimated_cost,
            status=TaskStatus.CREATED,
        )

        # 4. Save task
        saved_task = await self.task_repository.create(task)

        # 5. Deduct balance (temporary hold)
        try:
            user.deduct_balance(estimated_cost)
            await self.user_repository.update(user)
        except Exception as e:
            # If deduction fails, mark task as failed
            task.mark_failed(str(e))
            await self.task_repository.update(task)
            raise

        # 6. Queue for processing (async)
        # In real implementation, this would be sent to a message queue
        task.mark_queued()
        await self.task_repository.update(task)

        return GenerateContentResponse(
            task_id=saved_task.id,
            status=saved_task.status,
            estimated_cost=estimated_cost,
        )


class ProcessGenerationTaskUseCase:
    """Use-case для обработки задачи генерации контента.

    Отвечает за выполнение задачи через внешнего провайдера,
    обновление статуса задачи, обработку ошибок и возврат средств при неудаче.
    """
    def __init__(
        self,
        task_repository: GenerationTaskRepository,
        user_repository: UserRepository,
        provider_manager: ContentProvider,
    ):
        """Инициализирует use-case.

        Аргументы:
            task_repository: Репозиторий для работы с задачами генерации.
            user_repository: Репозиторий для работы с пользователями.
            provider_manager: Менеджер внешних провайдеров контента.
        """
        self.task_repository = task_repository
        self.user_repository = user_repository
        self.provider_manager = provider_manager

    async def execute(self, task_id: uuid.UUID) -> None:
        """Выполняет обработку задачи генерации.

        Шаги:
            1. Получает задачу по идентификатору.
            2. Проверяет, что задача находится в статусе QUEUED.
            3. Переводит задачу в статус PROCESSING.
            4. Выполняет генерацию через провайдера (изображение или видео).
            5. Обновляет статус задачи на COMPLETED или FAILED.
            6. В случае неудачи возвращает средства пользователю и выполняет retry логику.

        Аргументы:
            task_id: UUID задачи генерации.

        Исключения:
            GenerationTaskNotFoundError: Задача не найдена.
        """
        task = await self.task_repository.get_by_id(task_id)
        if not task:
            raise GenerationTaskNotFoundError(
                f"Generation task with id {task_id} not found"
            )

        if task.status != TaskStatus.QUEUED:
            return

        task.mark_processing()
        await self.task_repository.update(task)

        try:
            if task.generation_type in [
                GenerationType.IMAGE_FROM_PROMPT,
                GenerationType.IMAGE_FROM_IMAGE,
            ]:
                result = await self.provider_manager.execute_with_failover(
                    operation="generate_image",
                    prompt=task.prompt,
                    image_url=task.input_image_url,
                )
            else:
                result = await self.provider_manager.execute_with_failover(
                    operation="generate_video",
                    prompt=task.prompt,
                    image_url=task.input_image_url,
                )

            task.provider_task_id = result.get("task_id")
            await self.task_repository.update(task)

            # Poll for completion (simplified)
            # In production, use webhooks or separate worker
            output_url = result.get("output_url")
            if output_url:
                task.mark_completed(output_url)
                await self.task_repository.update(task)
            else:
                # Schedule status check
                task.mark_failed("No output URL received")
                await self.task_repository.update(task)
                # Refund user
                user = await self.user_repository.get_by_id(task.user_id)
                if user:
                    user.add_balance(task.cost)
                    await self.user_repository.update(user)

        except Exception as e:
            task.mark_failed(str(e))
            await self.task_repository.update(task)

            # Refund on failure
            user = await self.user_repository.get_by_id(task.user_id)
            if user:
                user.add_balance(task.cost)
                await self.user_repository.update(user)

            if task.can_retry():
                task.increment_retry()
                await self.task_repository.update(task)
                # Schedule retry
                raise  # Will be caught by retry mechanism
            else:
                # Max retries exhausted, move to dead letter queue
                task.mark_dead_letter(
                    f"Max retries ({task.max_retries}) exhausted: {e}"
                )
                await self.task_repository.update(task)
                # Log dead letter event
                logger.warning(
                    f"Task {task.id} moved to dead letter queue after {task.retry_count} retries. Reason: {e}"
                )
