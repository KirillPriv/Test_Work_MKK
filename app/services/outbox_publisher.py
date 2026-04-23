import asyncio
import logging
from datetime import datetime, timezone

from sqlalchemy import select

from app.broker.rabbit import PAYMENTS_NEW_ROUTING_KEY, create_broker, declare_rabbit_topology, payments_exchange
from app.core.config import settings
from app.db.models.outbox import Outbox, OutboxStatus
from app.db.session import async_session_maker

logger = logging.getLogger(__name__)


class OutboxPublisher:
    def __init__(self) -> None:
        self._broker = create_broker()
        self._task: asyncio.Task | None = None
        self._stopped = asyncio.Event()

    async def start(self) -> None:
        await declare_rabbit_topology()
        await self._broker.connect()
        self._stopped.clear()
        self._task = asyncio.create_task(self._run())
        logger.info("Outbox publisher started")

    async def stop(self) -> None:
        self._stopped.set()
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        await self._broker.close()
        logger.info("Outbox publisher stopped")

    async def _run(self) -> None:
        while not self._stopped.is_set():
            try:
                await self.publish_once()
            except Exception:
                logger.exception("Outbox publisher iteration failed")
            await asyncio.sleep(settings.outbox_poll_interval)

    async def publish_once(self) -> None:
        async with async_session_maker() as session:
            result = await session.execute(
                select(Outbox)
                .where(Outbox.status == OutboxStatus.NEW)
                .order_by(Outbox.created_at)
                .limit(20)
                .with_for_update(skip_locked=True)
            )
            events = list(result.scalars().all())

            for event in events:
                try:
                    event.attempts += 1
                    await self._broker.publish(
                        event.payload,
                        exchange=payments_exchange,
                        routing_key=PAYMENTS_NEW_ROUTING_KEY,
                    )
                    event.status = OutboxStatus.PUBLISHED
                    event.published_at = datetime.now(timezone.utc)
                    event.last_error = None
                    logger.info("Published outbox event %s for payment %s", event.id, event.aggregate_id)
                except Exception as exc:
                    event.last_error = str(exc)
                    logger.exception("Failed to publish outbox event %s", event.id)

            await session.commit()
