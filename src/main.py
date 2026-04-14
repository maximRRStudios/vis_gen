import asyncio
import logging
import os
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Security, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import APIKeyHeader
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.dto.api import (
    GenerationResponse,
    GenerationType,
    ImageGenerationRequest,
    TaskStatusResponse,
    UserBalanceResponse,
    UserTasksResponse,
    VideoGenerationRequest,
)
from src.application.dto.webhook import BalanceWebhookRequest
from src.application.services.generation_worker import GenerationWorker
from src.application.services.webhook_worker import WebhookWorker
from src.application.use_cases.process_webhook import (
    ProcessWebhookRequest,
    ProcessWebhookUseCase,
)
from src.infrastructure.config.logging import RequestLoggingMiddleware, setup_logging
from src.infrastructure.database.session import Base, engine, get_session
from src.infrastructure.external_apis.provider_manager import provider_manager
from src.infrastructure.metrics.prometheus_metrics import metrics_collector
from src.infrastructure.repositories.user_repository_impl import UserRepositoryImpl
from src.infrastructure.repositories.webhook_repository_impl import (
    WebhookRepositoryImpl,
)
from src.presentation.dependencies.auth import CurrentUser
from src.presentation.middleware.auth import AuthenticationMiddleware
from src.presentation.middleware.rate_limit import RateLimitMiddleware

# Настройка логирования
setup_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """События жизненного цикла приложения: запуск и завершение."""
    # Startup
    logger.info("Starting VisGen API service")

    # Skip database table creation in testing mode
    if os.getenv("TESTING") != "true":
        # Create database tables (in production use migrations)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    # Start background tasks (only in non-testing mode)
    generation_worker = GenerationWorker(content_provider=provider_manager)
    webhook_worker = WebhookWorker()
    if os.getenv("TESTING") != "true":
        # In production, start workers in separate tasks
        asyncio.create_task(generation_worker.start())
        asyncio.create_task(webhook_worker.start())

    yield

    # Shutdown
    logger.info("Shutting down VisGen API service")
    await engine.dispose()


# Создание FastAPI приложения
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False, scheme_name="api_key")

app = FastAPI(
    title="VisGen API",
    description="Микросервис для генерации контента с использованием Fal.ai API",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Request logging middleware
app.add_middleware(RequestLoggingMiddleware)

# Authentication middleware
app.add_middleware(AuthenticationMiddleware)

# Rate limiting middleware (комментируем для тестирования)
app.add_middleware(RateLimitMiddleware)


# Health check endpoint
@app.get("/health", tags=["monitoring"])
async def health_check():
    """Эндпоинт проверки работоспособности для балансировщиков нагрузки и мониторинга."""
    return {"status": "healthy", "service": "vis_gen"}


# Metrics endpoint for Prometheus
@app.get("/metrics", tags=["monitoring"])
async def get_metrics():
    """Эндпоинт метрик Prometheus."""
    from fastapi.responses import Response

    metrics_data = metrics_collector.get_metrics()
    return Response(content=metrics_data, media_type="text/plain")


# User endpoints
@app.get(
    "/api/v1/user/balance",
    tags=["users"],
    response_model=UserBalanceResponse,
    dependencies=[Security(api_key_header)],
)
async def get_user_balance(user: CurrentUser):
    """Получает текущий баланс пользователя.

    Возвращает текущий баланс аутентифицированного пользователя в токенах.
    """
    return UserBalanceResponse(
        user_id=str(user.id), balance=user.balance, currency="tokens"
    )


@app.get(
    "/api/v1/user/tasks",
    tags=["users"],
    response_model=UserTasksResponse,
    dependencies=[Security(api_key_header)],
)
async def get_user_tasks(limit: int = 10, offset: int = 0):
    """Получает задачи генерации пользователя.

    Возвращает постраничный список задач генерации для аутентифицированного пользователя.
    """
    # TODO: Implement with real data
    return UserTasksResponse(
        tasks=[],
        total=0,
        limit=limit,
        offset=offset,
    )


# Generation endpoints
@app.post(
    "/api/v1/generate/image",
    tags=["generation"],
    status_code=status.HTTP_202_ACCEPTED,
    response_model=GenerationResponse,
    dependencies=[Security(api_key_header)],
)
async def generate_image(
    request: ImageGenerationRequest,
):
    """Генерирует изображение по промпту или изображение+промпт с использованием Fal.ai.

    Принимает JSON-запрос с полями prompt, generation_type и опциональным image_url.
    Возвращает идентификатор задачи для отслеживания прогресса генерации.
    """
    logger.info(f"Image generation requested: {request.prompt[:50]}...")

    # Validate generation_type vs image_url
    if (
        request.generation_type == GenerationType.IMAGE_FROM_IMAGE
        and not request.image_url
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="image_url is required for image_from_image generation",
        )

    try:
        # Use provider manager with failover
        result = await provider_manager.execute_with_failover(
            operation="generate_image",
            prompt=request.prompt,
            image_url=(
                request.image_url
                if request.generation_type == GenerationType.IMAGE_FROM_IMAGE
                else None
            ),
        )
        # result is a dict with task_id, status, output_url, etc.
        return GenerationResponse(
            task_id=result.get("task_id", ""),
            status=result.get("status", "pending"),
            estimated_cost=10,  # TODO: get real cost from estimation
            message="Generation task submitted via provider manager",
            output_url=result.get("output_url"),
        )
    except Exception as e:
        logger.error(f"Image generation failed with all providers: {e}")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"External service error: {str(e)}",
        ) from e


@app.post(
    "/api/v1/generate/video",
    tags=["generation"],
    status_code=status.HTTP_202_ACCEPTED,
    response_model=GenerationResponse,
    dependencies=[Security(api_key_header)],
)
async def generate_video(
    request: VideoGenerationRequest,
):
    """Генерирует видео по промпту или изображение+промпт с использованием Fal.ai.

    Принимает JSON-запрос с полями prompt, generation_type и опциональным image_url.
    Возвращает идентификатор задачи для отслеживания прогресса генерации.
    """
    logger.info(f"Video generation requested: {request.prompt[:50]}...")

    # Validate generation_type vs image_url
    if (
        request.generation_type == GenerationType.VIDEO_FROM_IMAGE
        and not request.image_url
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="image_url is required for video_from_image generation",
        )

    try:
        # Use provider manager with failover
        result = await provider_manager.execute_with_failover(
            operation="generate_video",
            prompt=request.prompt,
            image_url=(
                request.image_url
                if request.generation_type == GenerationType.VIDEO_FROM_IMAGE
                else None
            ),
        )
        # result is a dict with task_id, status, output_url, etc.
        return GenerationResponse(
            task_id=result.get("task_id", ""),
            status=result.get("status", "pending"),
            estimated_cost=50,  # TODO: get real cost from estimation
            message="Generation task submitted via provider manager",
            output_url=result.get("output_url"),
        )
    except Exception as e:
        logger.error(f"Video generation failed with all providers: {e}")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"External service error: {str(e)}",
        ) from e


@app.get(
    "/api/v1/tasks/{task_id}/status",
    tags=["generation"],
    response_model=TaskStatusResponse,
    dependencies=[Security(api_key_header)],
)
async def get_task_status(task_id: str):
    """Получает статус задачи генерации от Fal.ai.

    Возвращает детальную информацию о задаче генерации, включая
    текущий статус, URL результата, сообщения об ошибках и временные метки.
    """
    try:
        # Use provider manager with failover
        result = await provider_manager.execute_with_failover(
            operation="get_task_status",
            task_id=task_id,
        )
        # result is a dict with task_id, status, output_url, error, etc.
        # TODO: Get real timestamps from database
        return TaskStatusResponse(
            task_id=result.get("task_id", task_id),
            status=result.get("status", "unknown"),
            prompt=result.get("prompt"),
            generation_type=result.get("generation_type"),
            created_at="2024-01-01T00:00:00Z",  # TODO: get from metadata
            updated_at=None,  # TODO: get from metadata
            completed_at=result.get("completed_at"),
            output_url=result.get("output_url"),
            error_message=result.get("error"),
            cost=result.get("cost"),
            dead_letter_reason=result.get("dead_letter_reason"),
        )
    except Exception as e:
        logger.error(f"Task status check failed with all providers: {e}")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"External service error: {str(e)}",
        ) from e


# Webhook endpoints
@app.post(
    "/api/v1/webhook/balance",
    tags=["webhooks"],
    dependencies=[Security(api_key_header)],
)
async def balance_webhook(
    request: BalanceWebhookRequest,
    db_session: AsyncSession = Depends(get_session),
):
    """Вебхук для пополнения баланса пользователя.

    Принимает external_user_id и сумму для добавления к балансу пользователя.
    Возвращает идентификатор вебхука и обновлённый баланс.
    """
    logger.info(
        f"Balance webhook: user={request.external_user_id}, amount={request.amount}"
    )

    # Create repository instances
    user_repository = UserRepositoryImpl(db_session)
    webhook_repository = WebhookRepositoryImpl(db_session)

    # Create use case
    use_case = ProcessWebhookUseCase(
        webhook_repository=webhook_repository,
        user_repository=user_repository,
    )

    # Execute
    process_request = ProcessWebhookRequest(
        external_user_id=request.external_user_id,
        amount=request.amount,
        payload=request.payload,
    )

    try:
        response = await use_case.execute(process_request)
        return {
            "webhook_id": str(response.webhook_id),
            "status": response.status.value,
            "user_balance": response.user_balance,
            "message": "Balance updated successfully",
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        ) from e
    except Exception as e:
        logger.error(f"Webhook processing failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error",
        ) from e


@app.get(
    "/api/v1/webhook/{webhook_id}/status",
    tags=["webhooks"],
    dependencies=[Security(api_key_header)],
)
async def get_webhook_status(webhook_id: str):
    """Получает статус доставки вебхука."""
    # TODO: Implement with real webhook lookup
    return {
        "webhook_id": webhook_id,
        "status": "delivered",
        "retry_count": 0,
        "delivered_at": "2024-01-01T00:00:00Z",
    }


# Root endpoint
@app.get("/")
async def root():
    """Корневой эндпоинт с информацией об API."""
    return {
        "service": "VisGen API",
        "version": "1.0.0",
        "description": "Микросервис для генерации контента с использованием Fal.ai API",
        "docs": "/docs",
        "health": "/health",
        "metrics": "/metrics",
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "src.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info",
    )
