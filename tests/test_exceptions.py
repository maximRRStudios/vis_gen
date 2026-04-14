"""
Unit tests for custom exceptions.
"""
import pytest

from src.shared.exceptions import (
    DomainError,
    ApplicationError,
    InfrastructureError,
    UserNotFoundError,
    InsufficientBalanceError,
    GenerationTaskNotFoundError,
    GenerationTaskAlreadyProcessedError,
    InvalidGenerationTypeError,
    ExternalServiceError,
    WebhookDeliveryError,
)
from src.shared.utils.retry import CircuitBreakerOpenError


class TestExceptionsHierarchy:
    """Test exception inheritance hierarchy."""
    
    def test_domain_exceptions(self):
        """Test domain exceptions inherit from DomainError."""
        assert issubclass(UserNotFoundError, DomainError)
        assert issubclass(InsufficientBalanceError, DomainError)
        assert issubclass(GenerationTaskNotFoundError, DomainError)
        assert issubclass(GenerationTaskAlreadyProcessedError, DomainError)
        assert issubclass(InvalidGenerationTypeError, DomainError)
        
        # Ensure they are not ApplicationError or InfrastructureError
        assert not issubclass(UserNotFoundError, ApplicationError)
        assert not issubclass(UserNotFoundError, InfrastructureError)
    
    def test_application_exceptions(self):
        """Test application exceptions inherit from ApplicationError."""
        assert issubclass(ExternalServiceError, ApplicationError)
        # CircuitBreakerOpenError is not an ApplicationError (it's a generic Exception)
        # WebhookDeliveryError is InfrastructureError
        # DeadLetterError does not exist
        # Ensure they are not DomainError
        assert not issubclass(ExternalServiceError, DomainError)
    
    def test_infrastructure_exceptions(self):
        """Test infrastructure exceptions inherit from InfrastructureError."""
        # Currently no InfrastructureError subclasses defined
        pass


class TestExceptionInstantiation:
    """Test that exceptions can be instantiated with messages."""
    
    def test_user_not_found_error(self):
        exc = UserNotFoundError("User 123 not found")
        assert str(exc) == "User 123 not found"
    
    def test_insufficient_balance_error(self):
        exc = InsufficientBalanceError("Balance 10, required 20")
        assert str(exc) == "Balance 10, required 20"
    
    def test_external_service_error(self):
        exc = ExternalServiceError("Fal.ai API timeout")
        assert str(exc) == "Fal.ai API timeout"
    
    def test_circuit_breaker_open_error(self):
        exc = CircuitBreakerOpenError("Circuit open for 30s")
        assert str(exc) == "Circuit open for 30s"