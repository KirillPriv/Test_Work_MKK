from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest

from app.core.config import settings
from app.db.models.payment import Currency, PaymentStatus
from app.schemas.payment import WebhookPayload
from app.services import webhook


class FakeResponse:
    def __init__(self, should_fail: bool) -> None:
        self.should_fail = should_fail

    def raise_for_status(self) -> None:
        if self.should_fail:
            raise RuntimeError("webhook failed")


class FakeAsyncClient:
    attempts = 0

    def __init__(self, timeout: float) -> None:
        self.timeout = timeout

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return None

    async def post(self, url: str, json: dict) -> FakeResponse:
        type(self).attempts += 1
        return FakeResponse(should_fail=type(self).attempts < 3)


def _payload() -> WebhookPayload:
    now = datetime.now(timezone.utc)
    return WebhookPayload(
        payment_id=uuid4(),
        status=PaymentStatus.SUCCEEDED,
        amount=Decimal("100.00"),
        currency=Currency.EUR,
        description="Test payment",
        metadata={"order_id": "1001"},
        created_at=now,
        processed_at=now,
    )


@pytest.mark.asyncio
async def test_send_webhook_retries_until_success(monkeypatch) -> None:
    FakeAsyncClient.attempts = 0
    monkeypatch.setattr(settings, "webhook_retry_count", 3)
    monkeypatch.setattr(settings, "webhook_backoff_base", 0)
    monkeypatch.setattr(webhook.httpx, "AsyncClient", FakeAsyncClient)

    result = await webhook.send_webhook("https://example.com/webhook", _payload())

    assert result is True
    assert FakeAsyncClient.attempts == 3

