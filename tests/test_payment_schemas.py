from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.db.models.payment import Currency
from app.schemas.payment import PaymentCreateRequest


def test_payment_create_request_validates_successfully() -> None:
    request = PaymentCreateRequest(
        amount=Decimal("100.50"),
        currency=Currency.RUB,
        description="Test payment",
        metadata={"order_id": "1001"},
        webhook_url="https://example.com/webhook",
    )

    assert request.amount == Decimal("100.50")
    assert request.currency == Currency.RUB
    assert request.metadata == {"order_id": "1001"}


def test_payment_create_request_rejects_unknown_currency() -> None:
    with pytest.raises(ValidationError):
        PaymentCreateRequest(
            amount=Decimal("100.50"),
            currency="GBP",
            description="Test payment",
            metadata={},
            webhook_url="https://example.com/webhook",
        )


def test_payment_create_request_rejects_negative_amount() -> None:
    with pytest.raises(ValidationError):
        PaymentCreateRequest(
            amount=Decimal("-1.00"),
            currency=Currency.USD,
            description="Test payment",
            metadata={},
            webhook_url="https://example.com/webhook",
        )

