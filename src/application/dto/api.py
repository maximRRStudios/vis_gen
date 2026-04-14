from enum import StrEnum

from pydantic import BaseModel, Field


class GenerationType(StrEnum):
    """Тип генерации контента"""

    IMAGE_FROM_PROMPT = "image_from_prompt"
    IMAGE_FROM_IMAGE = "image_from_image"
    VIDEO_FROM_PROMPT = "video_from_prompt"
    VIDEO_FROM_IMAGE = "video_from_image"


class ImageGenerationRequest(BaseModel):
    """Запрос на генерацию изображения"""

    prompt: str = Field(
        ..., min_length=1, max_length=1000, description="Текстовое описание изображения"
    )
    generation_type: GenerationType = Field(
        default=GenerationType.IMAGE_FROM_PROMPT,
        description="Тип генерации: image_from_prompt или image_from_image",
    )
    image_url: str | None = Field(
        None,
        description="URL исходного изображения для image_from_image (обязательно при generation_type=image_from_image)",
    )

    class Config:
        json_schema_extra = {
            "example": {
                "prompt": "A beautiful sunset over mountains with reflection in lake",
                "generation_type": "image_from_prompt",
                "image_url": None,
            }
        }


class VideoGenerationRequest(BaseModel):
    """Запрос на генерацию видео"""

    prompt: str = Field(
        ..., min_length=1, max_length=1000, description="Текстовое описание видео"
    )
    generation_type: GenerationType = Field(
        default=GenerationType.VIDEO_FROM_PROMPT,
        description="Тип генерации: video_from_prompt или video_from_image",
    )
    image_url: str | None = Field(
        None,
        description="URL исходного изображения для video_from_image (обязательно при generation_type=video_from_image)",
    )

    class Config:
        json_schema_extra = {
            "example": {
                "prompt": "A beautiful sunset over mountains with moving clouds",
                "generation_type": "video_from_prompt",
                "image_url": None,
            }
        }


class GenerationResponse(BaseModel):
    """Ответ на запрос генерации"""

    task_id: str = Field(..., description="Идентификатор задачи генерации")
    status: str = Field(
        ..., description="Статус задачи: pending, processing, completed, failed"
    )
    estimated_cost: int = Field(
        ..., ge=0, description="Ориентировочная стоимость в токенах"
    )
    message: str = Field(..., description="Сообщение для пользователя")
    output_url: str | None = Field(
        None, description="URL сгенерированного контента (если готово)"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "task_id": "550e8400-e29b-41d4-a716-446655440002",
                "status": "pending",
                "estimated_cost": 100,
                "message": "Generation task submitted via provider manager",
                "output_url": None,
            }
        }


class TaskStatusResponse(BaseModel):
    """Статус задачи генерации"""

    task_id: str = Field(..., description="Идентификатор задачи")
    status: str = Field(
        ..., description="Статус: pending, processing, completed, failed, dead_letter"
    )
    prompt: str | None = Field(None, description="Промпт, использованный для генерации")
    generation_type: str | None = Field(None, description="Тип генерации")
    created_at: str = Field(..., description="Время создания задачи")
    updated_at: str | None = Field(
        None, description="Время последнего обновления задачи"
    )
    completed_at: str | None = Field(None, description="Время завершения задачи")
    output_url: str | None = Field(None, description="URL сгенерированного контента")
    error_message: str | None = Field(
        None, description="Сообщение об ошибке (если статус failed)"
    )
    cost: int | None = Field(None, ge=0, description="Фактическая стоимость в токенах")
    dead_letter_reason: str | None = Field(
        None, description="Причина попадания в dead letter (если статус dead_letter)"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "task_id": "550e8400-e29b-41d4-a716-446655440002",
                "status": "completed",
                "prompt": "A beautiful sunset over mountains",
                "generation_type": "image_from_prompt",
                "created_at": "2026-04-10T03:30:00Z",
                "updated_at": "2026-04-10T03:30:30Z",
                "completed_at": "2026-04-10T03:31:00Z",
                "output_url": "https://cdn.fal.ai/generations/12345.png",
                "error_message": None,
                "cost": 100,
                "dead_letter_reason": None,
            }
        }


class UserBalanceResponse(BaseModel):
    """Баланс пользователя"""

    user_id: str = Field(..., description="Идентификатор пользователя")
    balance: int = Field(..., ge=0, description="Текущий баланс в токенах")
    currency: str = Field(default="tokens", description="Валюта баланса")

    class Config:
        json_schema_extra = {
            "example": {
                "user_id": "550e8400-e29b-41d4-a716-446655440000",
                "balance": 1500,
                "currency": "tokens",
            }
        }


class TaskItem(BaseModel):
    """Элемент списка задач"""

    id: str = Field(..., description="Идентификатор задачи")
    prompt: str = Field(..., description="Промпт")
    generation_type: str = Field(..., description="Тип генерации")
    status: str = Field(..., description="Статус задачи")
    created_at: str = Field(..., description="Время создания")
    completed_at: str | None = Field(None, description="Время завершения")
    output_url: str | None = Field(None, description="URL результата")
    cost: int | None = Field(None, description="Стоимость")

    class Config:
        json_schema_extra = {
            "example": {
                "id": "550e8400-e29b-41d4-a716-446655440001",
                "prompt": "A beautiful sunset",
                "generation_type": "image_from_prompt",
                "status": "completed",
                "created_at": "2026-04-10T03:30:00Z",
                "completed_at": "2026-04-10T03:31:00Z",
                "output_url": "https://cdn.fal.ai/...",
                "cost": 100,
            }
        }


class UserTasksResponse(BaseModel):
    """Список задач пользователя"""

    tasks: list[TaskItem] = Field(..., description="Список задач")
    total: int = Field(..., ge=0, description="Общее количество задач")
    limit: int = Field(..., ge=1, description="Лимит на страницу")
    offset: int = Field(..., ge=0, description="Смещение")

    class Config:
        json_schema_extra = {
            "example": {
                "tasks": [
                    {
                        "id": "550e8400-e29b-41d4-a716-446655440001",
                        "prompt": "A beautiful sunset",
                        "generation_type": "image_from_prompt",
                        "status": "completed",
                        "created_at": "2026-04-10T03:30:00Z",
                        "completed_at": "2026-04-10T03:31:00Z",
                        "output_url": "https://cdn.fal.ai/...",
                        "cost": 100,
                    }
                ],
                "total": 5,
                "limit": 10,
                "offset": 0,
            }
        }


class ErrorResponse(BaseModel):
    """Модель ошибки API"""

    detail: str = Field(..., description="Описание ошибки")
    error_code: str | None = Field(None, description="Код ошибки")
    timestamp: str = Field(..., description="Время возникновения ошибки")

    class Config:
        json_schema_extra = {
            "example": {
                "detail": "Insufficient balance",
                "error_code": "INSUFFICIENT_BALANCE",
                "timestamp": "2026-04-10T03:40:00Z",
            }
        }
