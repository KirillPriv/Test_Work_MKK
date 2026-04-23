from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel

from app.db.models.payment import Currency


class PaymentCreatedEvent(BaseModel):
    payment_id: UUID
    amount: Decimal
    currency: Currency
    description: str
    metadata: dict
    webhook_url: str
    created_at: datetime

