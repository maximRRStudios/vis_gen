import asyncio
import pytest
import pytest_asyncio
import os
from datetime import datetime
from typing import AsyncGenerator, Generator
from unittest.mock import AsyncMock, Mock, patch

from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.infrastructure.database.session import Base, get_session
from src.main import app
from src.presentation.dependencies.auth import get_current_user
from src.infrastructure.database.models.user import UserModel
import uuid


# Set testing environment variable before any database operations
os.environ["TESTING"] = "true"

# Test database URL (in-memory SQLite for tests)
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"


@pytest.fixture(autouse=True)
def patch_database_settings(monkeypatch):
    """Patch database settings to use test database URL."""
    from src.infrastructure.config import database
    
    # Create a mock settings object
    class MockDatabaseSettings:
        pool_size = 20
        max_overflow = 10
        echo = False
        
        @property
        def url(self):
            return TEST_DATABASE_URL
        
        @property
        def sync_url(self):
            return TEST_DATABASE_URL
    
    mock_settings = MockDatabaseSettings()
    monkeypatch.setattr(database, 'database_settings', mock_settings)
    monkeypatch.setattr('src.infrastructure.database.session.database_settings', mock_settings)


@pytest.fixture(scope="session")
def event_loop() -> Generator:
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="function")
async def test_db_session() -> AsyncGenerator[AsyncSession, None]:
    """Create a fresh database session for each test."""
    engine = create_async_engine(
        TEST_DATABASE_URL,
        echo=False,
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    AsyncTestingSessionLocal = sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )
    
    async with AsyncTestingSessionLocal() as session:
        yield session
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    
    await engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def test_client(test_db_session: AsyncSession) -> AsyncGenerator[TestClient, None]:
    """Create a test client with overridden dependencies."""
    
    async def override_get_session() -> AsyncGenerator[AsyncSession, None]:
        yield test_db_session
    
    # Override dependencies
    app.dependency_overrides[get_session] = override_get_session
    
    with TestClient(app) as client:
        yield client
    
    # Clean up overrides
    app.dependency_overrides.clear()


@pytest.fixture
def mock_fal_client():
    """Mock Fal.ai client and provider manager for tests."""
    # Mock FalClient (for backward compatibility)
    with patch("src.infrastructure.external_apis.fal_client.FalClient") as fal_mock:
        fal_instance = AsyncMock()
        # Mock generate_image
        image_response = Mock()
        image_response.task_id = "fal_task_123"
        image_response.status = "queued"
        image_response.output_url = None
        fal_instance.generate_image = AsyncMock(return_value=image_response)
        # Mock generate_video
        video_response = Mock()
        video_response.task_id = "fal_task_456"
        video_response.status = "queued"
        video_response.output_url = None
        fal_instance.generate_video = AsyncMock(return_value=video_response)
        # Mock get_task_status
        status_response = Mock()
        status_response.task_id = "fal_task_123"
        status_response.status = "completed"
        status_response.output_url = "https://example.com/generated/image.jpg"
        status_response.error = None
        fal_instance.get_task_status = AsyncMock(return_value=status_response)
        fal_instance.estimate_cost = AsyncMock(return_value=10)
        fal_instance.close = AsyncMock()
        fal_mock.return_value = fal_instance
        
        # Mock provider_manager (used by endpoints)
        with patch("src.infrastructure.external_apis.provider_manager.provider_manager") as provider_mock:
            provider_instance = AsyncMock()
            # Mock execute_with_failover for different operations
            async def execute_with_failover_side_effect(operation, *args, **kwargs):
                mapping = {
                    "generate_image": {"task_id": "fal_task_123", "output_url": None},
                    "generate_video": {"task_id": "fal_task_456", "output_url": None},
                    "get_task_status": {"task_id": "fal_task_123", "status": "completed", "output_url": "https://example.com/generated/image.jpg"},
                    "estimate_cost": {"cost": 10},
                }
                return mapping[operation]
            provider_instance.execute_with_failover = AsyncMock(side_effect=execute_with_failover_side_effect)
            provider_mock.execute_with_failover = provider_instance.execute_with_failover
            provider_mock.get_current_provider = AsyncMock()
            provider_mock.rotate_provider = AsyncMock()
            
            # Also patch the imported provider_manager in src.main
            with patch("src.main.provider_manager", provider_mock):
                yield fal_instance


@pytest.fixture
def mock_user_repository():
    """Mock user repository for tests."""
    with patch("src.domain.repositories.user_repository.UserRepository") as mock:
        instance = AsyncMock()
        mock.return_value = instance
        yield instance


@pytest.fixture
def mock_task_repository():
    """Mock generation task repository for tests."""
    with patch("src.domain.repositories.generation_task_repository.GenerationTaskRepository") as mock:
        instance = AsyncMock()
        mock.return_value = instance
        yield instance


@pytest.fixture
def mock_webhook_repository():
    """Mock webhook repository for tests."""
    with patch("src.domain.repositories.webhook_repository.WebhookRepository") as mock:
        instance = AsyncMock()
        mock.return_value = instance
        yield instance


@pytest.fixture
def test_api_key():
    """Test API key for authentication."""
    return "test-api-key-1234567890"


@pytest.fixture
def test_user_data():
    """Test user data."""
    return {
        "id": "123e4567-e89b-12d3-a456-426614174000",
        "external_user_id": "test-external-id",
        "email": "test@example.com",
        "api_key": "test-api-key-1234567890",
        "balance": 1000,
        "is_active": True,
    }


@pytest.fixture
def test_generation_task_data():
    """Test generation task data."""
    return {
        "id": "223e4567-e89b-12d3-a456-426614174000",
        "user_id": "123e4567-e89b-12d3-a456-426614174000",
        "generation_type": "image_from_prompt",
        "status": "created",
        "prompt": "A beautiful sunset",
        "cost": 10,
        "provider": "fal.ai",
    }


@pytest.fixture
def test_webhook_data():
    """Test webhook data."""
    return {
        "external_user_id": "test-external-id",
        "amount": 100,
        "payload": {},
    }