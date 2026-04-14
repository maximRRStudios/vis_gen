import logging
import time
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import httpx

from src.domain.entities.user import User
from src.domain.entities.webhook_delivery import WebhookDelivery, WebhookStatus
from src.domain.repositories.user_repository import UserRepository
from src.domain.repositories.webhook_repository import WebhookRepository
from src.infrastructure.config.external import external_api_settings
from src.infrastructure.metrics.prometheus_metrics import metrics_collector

logger = logging.getLogger(__name__)


@dataclass
class ProcessWebhookRequest:
    """Запрос на обработку входящего вебхука пополнения баланса.

    Атрибуты:
        external_user_id: Внешний идентификатор пользователя.
        amount: Сумма пополнения в условных единицах.
        payload: Дополнительные данные вебхука.
    """
    external_user_id: str
    amount: int
    payload: dict


@dataclass
class ProcessWebhookResponse:
    """Ответ после обработки вебхука.

    Атрибуты:
        webhook_id: Идентификатор созданной записи о доставке вебхука.
        status: Статус доставки вебхука.
        user_balance: Новый баланс пользователя после пополнения.
    """
    webhook_id: uuid.UUID
    status: WebhookStatus
    user_balance: int


class ProcessWebhookUseCase:
    """Use-case для обработки входящего вебхука пополнения баланса.

    Находит или создаёт пользователя по external_user_id, создаёт запись
    о доставке вебхука, обновляет баланс пользователя и помечает вебхук как доставленный.
    """
    def __init__(
        self,
        webhook_repository: WebhookRepository,
        user_repository: UserRepository,
    ):
        """Инициализирует use-case.

        Аргументы:
            webhook_repository: Репозиторий для работы с вебхуками.
            user_repository: Репозиторий для работы с пользователями.
        """
        self.webhook_repository = webhook_repository
        self.user_repository = user_repository

    async def execute(self, request: ProcessWebhookRequest) -> ProcessWebhookResponse:
        """Выполняет обработку вебхука.

        Аргументы:
            request: Запрос с данными вебхука.

        Возвращает:
            Ответ с идентификатором вебхука, статусом и новым балансом пользователя.
        """
        # 1. Find user by external ID
        user = await self.user_repository.get_by_external_id(request.external_user_id)
        if not user:
            # Create user if not exists
            user = User(
                external_user_id=request.external_user_id,
                api_key=str(uuid.uuid4()),
            )
            user = await self.user_repository.create(user)

        # 2. Create webhook delivery record
        webhook = WebhookDelivery(
            external_user_id=request.external_user_id,
            amount=request.amount,
            payload=request.payload,
            status=WebhookStatus.PENDING,
        )
        webhook = await self.webhook_repository.create(webhook)

        # 3. Update user balance
        user.add_balance(request.amount)
        await self.user_repository.update(user)

        # 4. Mark webhook as delivered (simplified - in reality would call external service)
        webhook.mark_delivered(200, "Balance updated successfully")
        await self.webhook_repository.update(webhook)

        return ProcessWebhookResponse(
            webhook_id=webhook.id,
            status=webhook.status,
            user_balance=user.balance,
        )


class DeliverWebhookUseCase:
    """Use-case для доставки вебхука внешнему сервису.

    Отправляет HTTP POST запрос на указанный URL, обрабатывает ответы,
    управляет повторными попытками с экспоненциальным откатом и обновляет
    статус вебхука в репозитории.
    """
    def __init__(self, webhook_repository: WebhookRepository):
        """Инициализирует use-case.

        Аргументы:
            webhook_repository: Репозиторий для работы с вебхуками.
        """
        self.webhook_repository = webhook_repository
        self.client = httpx.AsyncClient(timeout=10)

    async def execute(self, webhook_id: uuid.UUID) -> None:
        """Выполняет доставку вебхука.

        Аргументы:
            webhook_id: Идентификатор вебхука, который нужно доставить.

        Исключения:
            ValueError: Если вебхук не найден.
        """
        webhook = await self.webhook_repository.get_by_id(webhook_id)
        if not webhook:
            raise ValueError("Webhook not found")

        if webhook.status == WebhookStatus.DELIVERED:
            logger.info(f"Webhook {webhook_id} already delivered, skipping")
            return

        logger.info(
            f"Delivering webhook {webhook_id} for user {webhook.external_user_id}, "
            f"attempt {webhook.retry_count + 1}/{webhook.max_retries}"
        )

        # Prepare payload for external service
        payload = {
            "external_user_id": webhook.external_user_id,
            "amount": webhook.amount,
            "timestamp": datetime.now(UTC).isoformat(),
        }

        start_time = time.time()
        try:
            response = await self.client.post(
                external_api_settings.payment_webhook_url,
                json=payload,
                headers={
                    "Content-Type": "application/json",
                    "X-Signature": self._generate_signature(payload),
                },
            )
            duration = time.time() - start_time

            if response.status_code < 400:
                logger.info(
                    f"Webhook {webhook_id} delivered successfully, "
                    f"status {response.status_code}"
                )
                webhook.mark_delivered(response.status_code, response.text)
                metrics_collector.record_webhook_delivery(
                    status="delivered",
                    external_user_id=webhook.external_user_id,
                    duration=duration,
                )
            else:
                logger.warning(
                    f"Webhook {webhook_id} delivery failed with status {response.status_code}: {response.text}"
                )
                # Schedule retry with exponential backoff
                if webhook.can_retry():
                    backoff_seconds = self._calculate_backoff_seconds(
                        webhook.retry_count
                    )
                    next_retry = datetime.now(UTC) + timedelta(seconds=backoff_seconds)
                    webhook.mark_retrying(next_retry)
                    logger.info(
                        f"Scheduled retry {webhook.retry_count + 1} for webhook {webhook_id} "
                        f"in {backoff_seconds} seconds"
                    )
                    metrics_collector.record_webhook_delivery(
                        status="retrying",
                        external_user_id=webhook.external_user_id,
                        duration=duration,
                    )
                    metrics_collector.record_webhook_retry(
                        webhook_id=str(webhook.id),
                        external_user_id=webhook.external_user_id,
                    )
                else:
                    logger.error(
                        f"Webhook {webhook_id} failed after {webhook.max_retries} retries"
                    )
                    webhook.mark_failed(response.status_code, response.text)
                    metrics_collector.record_webhook_delivery(
                        status="failed",
                        external_user_id=webhook.external_user_id,
                        duration=duration,
                    )

        except Exception as e:
            duration = time.time() - start_time
            logger.error(f"Webhook {webhook_id} delivery error: {e}")
            if webhook.can_retry():
                backoff_seconds = self._calculate_backoff_seconds(webhook.retry_count)
                next_retry = datetime.now(UTC) + timedelta(seconds=backoff_seconds)
                webhook.mark_retrying(next_retry)
                logger.info(
                    f"Scheduled retry {webhook.retry_count + 1} for webhook {webhook_id} "
                    f"in {backoff_seconds} seconds due to exception"
                )
                metrics_collector.record_webhook_delivery(
                    status="retrying",
                    external_user_id=webhook.external_user_id,
                    duration=duration,
                )
                metrics_collector.record_webhook_retry(
                    webhook_id=str(webhook.id),
                    external_user_id=webhook.external_user_id,
                )
            else:
                logger.error(
                    f"Webhook {webhook_id} failed after {webhook.max_retries} retries due to exception"
                )
                webhook.mark_failed(None, str(e))
                metrics_collector.record_webhook_delivery(
                    status="failed",
                    external_user_id=webhook.external_user_id,
                    duration=duration,
                )

        await self.webhook_repository.update(webhook)

    def _calculate_backoff_seconds(self, retry_count: int) -> int:
        """Вычисляет интервал до следующей попытки с экспоненциальным откатом и джиттером.

        Формула: base * 2^retry_count, ограниченная max_backoff, умноженная на случайный
        коэффициент от 0.7 до 1.3 (±30% джиттер).

        Аргументы:
            retry_count: Номер текущей попытки (0‑based).

        Возвращает:
            Интервал в секундах до следующей попытки.
        """
        import random

        base = 15  # seconds
        max_backoff = 3600  # 1 hour
        backoff = min(base * (2**retry_count), max_backoff)
        jitter = random.uniform(0.7, 1.3)  # ±30% jitter
        return int(backoff * jitter)

    def _generate_signature(self, payload: dict) -> str:
        """Генерирует подпись для payload с использованием секретного ключа.

        Аргументы:
            payload: Словарь с данными вебхука.

        Возвращает:
            SHA‑256 подпись в шестнадцатеричном представлении.
        """
        import hashlib
        import json

        secret = external_api_settings.payment_webhook_secret
        data = json.dumps(payload, sort_keys=True) + secret
        return hashlib.sha256(data.encode()).hexdigest()


class RetryFailedWebhooksUseCase:
    """Use-case для повторной отправки неудачных вебхуков.

    Получает из репозитория вебхуки, готовые к повторной попытке (статус RETRYING
    и next_retry_at в прошлом), и запускает для каждого use-case доставки.
    """
    def __init__(self, webhook_repository: WebhookRepository):
        """Инициализирует use-case.

        Аргументы:
            webhook_repository: Репозиторий для работы с вебхуками.
        """
        self.webhook_repository = webhook_repository
        self.deliver_use_case = DeliverWebhookUseCase(webhook_repository)

    async def execute(self, batch_size: int = 50) -> int:
        """Выполняет повторную отправку батча вебхуков.

        Аргументы:
            batch_size: Максимальное количество вебхуков для обработки.

        Возвращает:
            Количество успешно обработанных вебхуков.
        """
        # Get webhooks that need retry
        webhooks = await self.webhook_repository.get_pending_retries(batch_size)
        logger.info(f"Retrying {len(webhooks)} failed webhooks")
        processed = 0
        failed = 0

        for webhook in webhooks:
            if webhook.next_retry_at and webhook.next_retry_at > datetime.now(UTC):
                logger.debug(
                    f"Webhook {webhook.id} not ready for retry yet, next retry at {webhook.next_retry_at}"
                )
                continue

            logger.info(
                f"Processing retry for webhook {webhook.id}, "
                f"attempt {webhook.retry_count + 1}/{webhook.max_retries}"
            )
            try:
                await self.deliver_use_case.execute(webhook.id)
                processed += 1
                logger.info(f"Successfully processed retry for webhook {webhook.id}")
            except Exception as e:
                failed += 1
                logger.error(
                    f"Error processing retry for webhook {webhook.id}: {e}",
                    exc_info=True,
                )
                # Continue with other webhooks

        logger.info(
            f"Retry batch completed: {processed} processed, {failed} failed, "
            f"{len(webhooks) - processed - failed} skipped"
        )
        return processed
