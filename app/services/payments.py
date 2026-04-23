import logging
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.broker.contracts import PaymentCreatedEvent
from app.db.models.outbox import Outbox
from app.db.models.payment import Payment, PaymentStatus
from app.schemas.payment import PaymentCreateRequest

logger = logging.getLogger(__name__)


def _detail_response_data(payment: Payment) -> dict:
    return {
        "id": payment.id,
        "amount": payment.amount,
        "currency": payment.currency,
        "description": payment.description,
        "metadata": payment.metadata_,
        "status": payment.status,
        "idempotency_key": payment.idempotency_key,
        "webhook_url": payment.webhook_url,
        "created_at": payment.created_at,
        "processed_at": payment.processed_at,
    }


def _create_response_data(payment: Payment) -> dict:
    return {
        "payment_id": payment.id,
        "status": payment.status,
        "created_at": payment.created_at,
    }


async def create_payment(
    session: AsyncSession,
    request: PaymentCreateRequest,
    idempotency_key: str,
) -> tuple[Payment, bool]:
    payment = Payment(
        amount=request.amount,
        currency=request.currency,
        description=request.description,
        metadata_=request.metadata,
        status=PaymentStatus.PENDING,
        idempotency_key=idempotency_key,
        webhook_url=str(request.webhook_url),
    )

    try:
        session.add(payment)
        await session.flush()

        event = PaymentCreatedEvent(
            payment_id=payment.id,
            amount=payment.amount,
            currency=payment.currency,
            description=payment.description,
            metadata=payment.metadata_,
            webhook_url=payment.webhook_url,
            created_at=payment.created_at,
        )
        outbox = Outbox(
            event_type="payment.created",
            aggregate_id=payment.id,
            payload=event.model_dump(mode="json"),
        )
        session.add(outbox)
        await session.commit()
    except IntegrityError:
        await session.rollback()
        existing = await get_payment_by_idempotency_key(session, idempotency_key)
        if existing is None:
            raise
        logger.info("Idempotent request returned existing payment %s", existing.id)
        return existing, False

    await session.refresh(payment)
    logger.info("Created payment %s and outbox event %s", payment.id, outbox.id)
    return payment, True


async def get_payment_by_idempotency_key(session: AsyncSession, idempotency_key: str) -> Payment | None:
    result = await session.execute(select(Payment).where(Payment.idempotency_key == idempotency_key))
    return result.scalar_one_or_none()


async def get_payment_or_404(session: AsyncSession, payment_id: UUID) -> Payment:
    payment = await session.get(Payment, payment_id)
    if payment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found")
    return payment


def to_create_response(payment: Payment) -> dict:
    return _create_response_data(payment)


def to_detail_response(payment: Payment) -> dict:
    return _detail_response_data(payment)
