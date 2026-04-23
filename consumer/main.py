import asyncio
import logging
from datetime import datetime, timezone

from faststream import FastStream
from sqlalchemy import select

from app.broker.contracts import PaymentCreatedEvent
from app.broker.rabbit import (
    PAYMENTS_DLQ_ROUTING_KEY,
    create_broker,
    declare_rabbit_topology,
    payments_dlx,
    payments_exchange,
    payments_new_queue,
)
from app.core.config import settings
from app.core.logging import setup_logging
from app.db.models.payment import Payment, PaymentStatus
from app.db.session import async_session_maker
from app.schemas.payment import WebhookPayload
from app.services.gateway_emulator import emulate_payment_gateway
from app.services.webhook import send_webhook

setup_logging()
logger = logging.getLogger(__name__)

broker = create_broker()
app = FastStream(broker)


@app.on_startup
async def on_startup() -> None:
    await declare_rabbit_topology()


@broker.subscriber(payments_new_queue, payments_exchange)
async def handle_payment_created(event: PaymentCreatedEvent) -> None:
    logger.info("Received payment message %s", event.payment_id)

    for attempt in range(1, 4):
        try:
            await process_payment(event)
            return
        except Exception as exc:
            logger.exception(
                "Consumer attempt %s/3 failed for payment %s: %s",
                attempt,
                event.payment_id,
                exc,
            )
            if attempt < 3:
                await asyncio.sleep(2 ** (attempt - 1))

    await broker.publish(
        event.model_dump(mode="json"),
        exchange=payments_dlx,
        routing_key=PAYMENTS_DLQ_ROUTING_KEY,
    )
    logger.error("Payment message %s sent to DLQ after 3 failed attempts", event.payment_id)


async def process_payment(event: PaymentCreatedEvent) -> None:
    async with async_session_maker() as session:
        result = await session.execute(select(Payment).where(Payment.id == event.payment_id).with_for_update())
        payment = result.scalar_one_or_none()

        if payment is None:
            raise RuntimeError(f"Payment {event.payment_id} not found")

        if payment.status != PaymentStatus.PENDING or payment.processed_at is not None:
            logger.info("Payment %s is already processed, skipping", payment.id)
            return

        payment.status = await emulate_payment_gateway()
        payment.processed_at = datetime.now(timezone.utc)
        await session.commit()
        await session.refresh(payment)

    logger.info("Payment %s processed with status %s", payment.id, payment.status)

    payload = WebhookPayload(
        payment_id=payment.id,
        status=payment.status,
        amount=payment.amount,
        currency=payment.currency,
        description=payment.description,
        metadata=payment.metadata_,
        created_at=payment.created_at,
        processed_at=payment.processed_at,
    )
    await send_webhook(payment.webhook_url, payload)

