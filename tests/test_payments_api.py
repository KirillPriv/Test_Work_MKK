from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from uuid import UUID, uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1 import payments as payments_api
from app.api.v1.payments import router
from app.db.models.payment import Currency, PaymentStatus
from app.db.session import get_session


def _build_test_client() -> TestClient:
    app = FastAPI()
    app.include_router(router)

    async def override_session():
        yield None

    app.dependency_overrides[get_session] = override_session
    return TestClient(app)


def _payment(payment_id: UUID | None = None) -> SimpleNamespace:
    now = datetime.now(timezone.utc)
    return SimpleNamespace(
        id=payment_id or uuid4(),
        amount=Decimal("100.00"),
        currency=Currency.RUB,
        description="Test payment",
        metadata_={"order_id": "1001"},
        status=PaymentStatus.PENDING,
        idempotency_key="order-1001",
        webhook_url="https://example.com/webhook",
        created_at=now,
        processed_at=None,
    )


def test_create_payment_returns_accepted(monkeypatch) -> None:
    payment = _payment()

    async def fake_create_payment(session, request, idempotency_key):
        return payment, True

    monkeypatch.setattr(payments_api, "create_payment", fake_create_payment)
    client = _build_test_client()

    response = client.post(
        "/api/v1/payments",
        headers={"X-API-Key": "change-me", "Idempotency-Key": "order-1001"},
        json={
            "amount": "100.00",
            "currency": "RUB",
            "description": "Test payment",
            "metadata": {"order_id": "1001"},
            "webhook_url": "https://example.com/webhook",
        },
    )

    assert response.status_code == 202
    assert response.json()["payment_id"] == str(payment.id)
    assert response.json()["status"] == "pending"


def test_create_payment_requires_idempotency_key() -> None:
    client = _build_test_client()

    response = client.post(
        "/api/v1/payments",
        headers={"X-API-Key": "change-me"},
        json={
            "amount": "100.00",
            "currency": "RUB",
            "description": "Test payment",
            "metadata": {},
            "webhook_url": "https://example.com/webhook",
        },
    )

    assert response.status_code == 400


def test_get_payment_returns_detail(monkeypatch) -> None:
    payment = _payment()

    async def fake_get_payment_or_404(session, payment_id):
        return payment

    monkeypatch.setattr(payments_api, "get_payment_or_404", fake_get_payment_or_404)
    client = _build_test_client()

    response = client.get(f"/api/v1/payments/{payment.id}", headers={"X-API-Key": "change-me"})

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(payment.id)
    assert data["status"] == "pending"
    assert data["metadata"] == {"order_id": "1001"}

