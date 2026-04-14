"""
Unit tests for retry utilities.
"""
import pytest
import asyncio
from unittest.mock import AsyncMock, patch
from tenacity import RetryError

from src.shared.utils.retry import (
    RetryConfig,
    RetryManager,
    with_retry,
    DEFAULT_RETRY_CONFIG,
    API_RETRY_CONFIG,
    WEBHOOK_RETRY_CONFIG,
    CircuitBreakerOpenError,
)


class TestRetryConfig:
    """Test RetryConfig initialization."""
    
    def test_default_config(self):
        config = RetryConfig()
        assert config.max_attempts == 3
        assert config.max_delay == 30.0
        assert config.min_delay == 1.0
        assert config.multiplier == 2.0
        assert config.fixed_delay is None
        assert config.stop_after_delay_seconds is None
        assert config.retry_on_exceptions == (Exception,)
        assert config.wait_strategy == "exponential"
        assert config.jitter is True
    
    def test_custom_config(self):
        config = RetryConfig(
            max_attempts=5,
            max_delay=60.0,
            min_delay=0.5,
            multiplier=1.5,
            fixed_delay=2.0,
            stop_after_delay_seconds=10.0,
            retry_on_exceptions=(ValueError, TypeError),
            wait_strategy="fixed",
            jitter=False,
        )
        assert config.max_attempts == 5
        assert config.max_delay == 60.0
        assert config.min_delay == 0.5
        assert config.multiplier == 1.5
        assert config.fixed_delay == 2.0
        assert config.stop_after_delay_seconds == 10.0
        assert config.retry_on_exceptions == (ValueError, TypeError)
        assert config.wait_strategy == "fixed"
        assert config.jitter is False


class TestRetryManager:
    """Test RetryManager functionality."""
    
    @pytest.mark.asyncio
    async def test_execute_with_retry_success(self):
        """Test successful execution without retries."""
        manager = RetryManager()
        mock_func = AsyncMock(return_value="success")
        
        result = await manager.execute_with_retry(mock_func)
        assert result == "success"
        mock_func.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_execute_with_retry_retry_and_succeed(self):
        """Test retry after failure and eventual success."""
        manager = RetryManager()
        mock_func = AsyncMock(side_effect=[ValueError("fail"), ValueError("fail"), "success"])
        
        result = await manager.execute_with_retry(mock_func)
        assert result == "success"
        assert mock_func.call_count == 3
    
    @pytest.mark.asyncio
    async def test_execute_with_retry_exhausted(self):
        """Test retry exhaustion raises original exception (reraise=True)."""
        manager = RetryManager()
        mock_func = AsyncMock(side_effect=ValueError("always fail"))
        
        with pytest.raises(ValueError, match="always fail"):
            await manager.execute_with_retry(mock_func)
        assert mock_func.call_count == 3  # max_attempts = 3
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_open(self):
        """Test circuit breaker opens after too many failures."""
        manager = RetryManager()
        mock_func = AsyncMock(side_effect=ValueError("fail"))
        
        # First series of failures (3 times) should open circuit
        for _ in range(3):
            with pytest.raises(ValueError, match="fail"):
                await manager.execute_with_retry(mock_func)
        
        # Circuit should be open now
        assert manager.circuit_open is True
        
        # Next call should raise CircuitBreakerOpenError immediately
        with pytest.raises(CircuitBreakerOpenError):
            await manager.execute_with_retry(mock_func)
        
        # Circuit should reset after timeout (mock time)
        manager.circuit_open_until = None  # Simulate timeout passed
        manager.circuit_open = False
        
        # Should attempt again
        mock_func.side_effect = None
        mock_func.return_value = "success"
        result = await manager.execute_with_retry(mock_func)
        assert result == "success"


class TestWithRetryDecorator:
    """Test @with_retry decorator."""
    
    @pytest.mark.asyncio
    async def test_decorator_sync_function(self):
        """Test decorator on synchronous function."""
        call_count = 0
        
        @with_retry(RetryConfig(max_attempts=2))
        def sync_func():
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise ValueError("retry")
            return "done"
        
        # sync_func is decorated and returns a coroutine because retry_sync returns a coroutine
        result = await sync_func()
        assert result == "done"
        assert call_count == 2
    
    @pytest.mark.asyncio
    async def test_decorator_async_function(self):
        """Test decorator on asynchronous function."""
        call_count = 0
        
        @with_retry(RetryConfig(max_attempts=2))
        async def async_func():
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise ValueError("retry")
            return "done"
        
        result = await async_func()
        assert result == "done"
        assert call_count == 2
    
    @pytest.mark.asyncio
    async def test_decorator_with_custom_exceptions(self):
        """Test decorator only retries on specified exceptions."""
        call_count = 0
        
        @with_retry(RetryConfig(max_attempts=2, retry_on_exceptions=(ValueError,)))
        async def func():
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise ValueError("retry")
            else:
                raise TypeError("not retried")
        
        # First retry will catch ValueError, second attempt raises TypeError which is not retried
        with pytest.raises(TypeError):
            await func()
        assert call_count == 2


class TestPredefinedConfigs:
    """Test predefined retry configurations."""
    
    def test_default_config_values(self):
        assert DEFAULT_RETRY_CONFIG.max_attempts == 3
        assert DEFAULT_RETRY_CONFIG.wait_strategy == "exponential"
    
    def test_api_retry_config(self):
        assert API_RETRY_CONFIG.max_attempts == 3
        assert API_RETRY_CONFIG.max_delay == 30.0
        # API_RETRY_CONFIG retries on HTTP errors, not all exceptions
        from src.shared.utils.retry import HTTP_ERRORS
        assert API_RETRY_CONFIG.retry_on_exceptions == HTTP_ERRORS
    
    def test_webhook_retry_config(self):
        assert WEBHOOK_RETRY_CONFIG.max_attempts == 5
        assert WEBHOOK_RETRY_CONFIG.fixed_delay == 15.0
        assert WEBHOOK_RETRY_CONFIG.stop_after_delay_seconds == 300.0
        # wait_strategy defaults to "exponential" when fixed_delay is set
        # (fixed_delay overrides wait_strategy)