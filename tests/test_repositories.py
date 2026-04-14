"""
Unit tests for repository implementations.
"""
import pytest
import uuid
from datetime import datetime, timezone

from src.domain.entities.generation_task import GenerationTask, GenerationType, TaskStatus
from src.domain.entities.user import User
from src.domain.entities.webhook_delivery import WebhookDelivery, WebhookStatus
from src.infrastructure.repositories.generation_task_repository_impl import GenerationTaskRepositoryImpl
from src.infrastructure.repositories.user_repository_impl import UserRepositoryImpl
from src.infrastructure.repositories.webhook_repository_impl import WebhookRepositoryImpl


class TestGenerationTaskRepository:
    """Test generation task repository methods."""
    
    @pytest.mark.asyncio
    async def test_get_dead_letter_tasks(self, test_db_session):
        """Test retrieving dead letter tasks."""
        repo = GenerationTaskRepositoryImpl(test_db_session)
        
        # Create a task and mark it as dead letter
        task = GenerationTask(
            user_id=uuid.uuid4(),
            generation_type=GenerationType.IMAGE_FROM_PROMPT,
            status=TaskStatus.CREATED,
            prompt="test prompt",
        )
        created = await repo.create(task)
        
        # Mark as dead letter
        marked = await repo.mark_dead_letter(created.id, "Test reason")
        assert marked.status == TaskStatus.DEAD_LETTER
        assert marked.dead_letter_reason == "Test reason"
        assert marked.dead_letter_at is not None
        
        # Retrieve dead letter tasks
        dead_tasks = await repo.get_dead_letter_tasks()
        assert len(dead_tasks) == 1
        assert dead_tasks[0].id == created.id
        assert dead_tasks[0].status == TaskStatus.DEAD_LETTER
    
    @pytest.mark.asyncio
    async def test_mark_dead_letter(self, test_db_session):
        """Test marking a task as dead letter."""
        repo = GenerationTaskRepositoryImpl(test_db_session)
        
        task = GenerationTask(
            user_id=uuid.uuid4(),
            generation_type=GenerationType.IMAGE_FROM_PROMPT,
            status=TaskStatus.FAILED,
            prompt="test",
            retry_count=5,
        )
        created = await repo.create(task)
        
        # Mark as dead letter
        reason = "Max retries exceeded"
        updated = await repo.mark_dead_letter(created.id, reason)
        
        assert updated.status == TaskStatus.DEAD_LETTER
        assert updated.dead_letter_reason == reason
        assert updated.dead_letter_at is not None
        assert updated.updated_at is not None
        
        # Verify by fetching again
        fetched = await repo.get_by_id(created.id)
        assert fetched.status == TaskStatus.DEAD_LETTER
        assert fetched.dead_letter_reason == reason


class TestUserRepository:
    """Test user repository methods."""
    
    @pytest.mark.asyncio
    async def test_update_balance(self, test_db_session):
        """Test updating user balance."""
        repo = UserRepositoryImpl(test_db_session)
        
        user = User(
            external_user_id="test123",
            email="test@example.com",
            api_key="key123",
            balance=100,
        )
        created = await repo.create(user)
        
        # Add balance
        updated = await repo.update_balance(created.id, 50)
        assert updated.balance == 150
        
        # Deduct balance (via negative amount)
        updated2 = await repo.update_balance(created.id, -30)
        assert updated2.balance == 120


class TestWebhookRepository:
    """Test webhook repository methods."""
    
    @pytest.mark.asyncio
    async def test_get_pending_retries(self, test_db_session):
        """Test retrieving webhooks pending retry."""
        repo = WebhookRepositoryImpl(test_db_session)
        
        # Create a webhook with RETRYING status and next_retry_at in the past
        webhook = WebhookDelivery(
            external_user_id="user1",
            amount=100,
            status=WebhookStatus.RETRYING,
            next_retry_at=datetime.now(timezone.utc),
        )
        created = await repo.create(webhook)
        
        # Create another webhook with future retry (should not be included)
        future = datetime.now(timezone.utc).replace(year=2100)
        webhook2 = WebhookDelivery(
            external_user_id="user2",
            amount=200,
            status=WebhookStatus.RETRYING,
            next_retry_at=future,
        )
        await repo.create(webhook2)
        
        pending = await repo.get_pending_retries()
        # Only the first webhook should be returned (next_retry_at <= now)
        assert len(pending) == 1
        assert pending[0].id == created.id
    
    @pytest.mark.asyncio
    async def test_update_status(self, test_db_session):
        """Test updating webhook status."""
        repo = WebhookRepositoryImpl(test_db_session)
        
        webhook = WebhookDelivery(
            external_user_id="user1",
            amount=100,
            status=WebhookStatus.PENDING,
        )
        created = await repo.create(webhook)
        
        updated = await repo.update_status(
            created.id,
            WebhookStatus.DELIVERED,
            response_status=200,
            response_body="OK",
        )
        
        assert updated.status == WebhookStatus.DELIVERED
        assert updated.response_status == 200
        assert updated.response_body == "OK"
        assert updated.updated_at is not None