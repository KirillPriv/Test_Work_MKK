from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.v1.payments import router as payments_router
from app.core.logging import setup_logging
from app.services.outbox_publisher import OutboxPublisher

setup_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    publisher = OutboxPublisher()
    await publisher.start()
    try:
        yield
    finally:
        await publisher.stop()


app = FastAPI(title="Async Payment Processing Service", lifespan=lifespan)
app.include_router(payments_router)

