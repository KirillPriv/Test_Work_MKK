import asyncio
import logging

import httpx

from app.core.config import settings
from app.schemas.payment import WebhookPayload

logger = logging.getLogger(__name__)


async def send_webhook(webhook_url: str, payload: WebhookPayload) -> bool:
    data = payload.model_dump(mode="json")

    async with httpx.AsyncClient(timeout=settings.webhook_timeout) as client:
        for attempt in range(1, settings.webhook_retry_count + 1):
            try:
                response = await client.post(webhook_url, json=data)
                response.raise_for_status()
                logger.info("Webhook sent for payment %s on attempt %s", payload.payment_id, attempt)
                return True
            except Exception as exc:
                logger.warning(
                    "Webhook attempt %s/%s failed for payment %s: %s",
                    attempt,
                    settings.webhook_retry_count,
                    payload.payment_id,
                    exc,
                )
                if attempt < settings.webhook_retry_count:
                    await asyncio.sleep(settings.webhook_backoff_base * (2 ** (attempt - 1)))

    logger.error("Webhook final failure for payment %s", payload.payment_id)
    return False

