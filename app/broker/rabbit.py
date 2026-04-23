from faststream.rabbit import ExchangeType, RabbitBroker, RabbitExchange, RabbitQueue
import aio_pika

from app.core.config import settings

PAYMENTS_EXCHANGE_NAME = "payments.exchange"
PAYMENTS_NEW_QUEUE = "payments.new"
PAYMENTS_NEW_ROUTING_KEY = "payments.new"
PAYMENTS_DLX_NAME = "payments.dlx"
PAYMENTS_DLQ = "payments.dlq"
PAYMENTS_DLQ_ROUTING_KEY = "payments.dlq"

payments_exchange = RabbitExchange(
    PAYMENTS_EXCHANGE_NAME,
    type=ExchangeType.DIRECT,
    durable=True,
)

payments_dlx = RabbitExchange(
    PAYMENTS_DLX_NAME,
    type=ExchangeType.DIRECT,
    durable=True,
)

payments_new_queue = RabbitQueue(
    PAYMENTS_NEW_QUEUE,
    routing_key=PAYMENTS_NEW_ROUTING_KEY,
    durable=True,
    arguments={
        "x-dead-letter-exchange": PAYMENTS_DLX_NAME,
        "x-dead-letter-routing-key": PAYMENTS_DLQ_ROUTING_KEY,
    },
)

payments_dlq = RabbitQueue(
    PAYMENTS_DLQ,
    routing_key=PAYMENTS_DLQ_ROUTING_KEY,
    durable=True,
)


def create_broker() -> RabbitBroker:
    return RabbitBroker(settings.rabbitmq_url)


async def declare_rabbit_topology() -> None:
    connection = await aio_pika.connect_robust(settings.rabbitmq_url)
    async with connection:
        channel = await connection.channel()

        exchange = await channel.declare_exchange(PAYMENTS_EXCHANGE_NAME, aio_pika.ExchangeType.DIRECT, durable=True)
        dlx = await channel.declare_exchange(PAYMENTS_DLX_NAME, aio_pika.ExchangeType.DIRECT, durable=True)

        queue = await channel.declare_queue(
            PAYMENTS_NEW_QUEUE,
            durable=True,
            arguments={
                "x-dead-letter-exchange": PAYMENTS_DLX_NAME,
                "x-dead-letter-routing-key": PAYMENTS_DLQ_ROUTING_KEY,
            },
        )
        dlq = await channel.declare_queue(PAYMENTS_DLQ, durable=True)

        await queue.bind(exchange, routing_key=PAYMENTS_NEW_ROUTING_KEY)
        await dlq.bind(dlx, routing_key=PAYMENTS_DLQ_ROUTING_KEY)
