"""
Custom exceptions for the VisGen application.
"""


class DomainError(Exception):
    """Базовое исключение для ошибок доменного слоя."""

    pass


class ApplicationError(Exception):
    """Базовое исключение для ошибок слоя приложения."""

    pass


class InfrastructureError(Exception):
    """Базовое исключение для ошибок инфраструктурного слоя."""

    pass


# Domain exceptions
class UserNotFoundError(DomainError):
    """Вызывается, когда пользователь не найден."""

    pass


class InsufficientBalanceError(DomainError):
    """Вызывается, когда у пользователя недостаточно баланса для операции."""

    pass


class GenerationTaskNotFoundError(DomainError):
    """Вызывается, когда задача генерации не найдена."""

    pass


class GenerationTaskAlreadyProcessedError(DomainError):
    """Вызывается при попытке обработать уже завершенную/неудачную задачу."""

    pass


class InvalidGenerationTypeError(DomainError):
    """Вызывается при указании недопустимого типа генерации."""

    pass


# Application exceptions
class ExternalServiceError(ApplicationError):
    """Вызывается при сбое внешнего сервиса (например, Fal.ai API)."""

    pass


class ProviderUnavailableError(ExternalServiceError):
    """Вызывается, когда все провайдеры недоступны."""

    pass


class RateLimitExceededError(ApplicationError):
    """Вызывается при превышении лимита запросов."""

    pass


class AuthenticationError(ApplicationError):
    """Вызывается при неудачной аутентификации."""

    pass


class ValidationError(ApplicationError):
    """Вызывается при неудачной валидации входных данных."""

    pass


# Infrastructure exceptions
class DatabaseError(InfrastructureError):
    """Вызывается при сбое операции с базой данных."""

    pass


class RepositoryError(InfrastructureError):
    """Вызывается при сбое операции репозитория."""

    pass


class WebhookDeliveryError(InfrastructureError):
    """Вызывается при неудачной доставке вебхука после всех попыток повтора."""

    pass
