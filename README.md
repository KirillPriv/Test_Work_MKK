# Async Payment Processing Service

Микросервис для асинхронной обработки платежей по тестовому заданию.

API принимает платеж, атомарно создает запись `payments` и событие в `outbox`, отдельный outbox publisher публикует событие в RabbitMQ, consumer обрабатывает платеж, обновляет PostgreSQL и отправляет webhook.

## Стек

- FastAPI
- Pydantic v2
- SQLAlchemy 2.0 async
- PostgreSQL
- RabbitMQ
- FastStream
- Alembic
- Docker / docker-compose

## Поток обработки

```text
POST /api/v1/payments
  -> validate X-API-Key and Idempotency-Key
  -> create payment(status=pending) + outbox event in one DB transaction
  -> return HTTP 202

Outbox publisher
  -> reads outbox rows with status=new
  -> publishes event to RabbitMQ exchange payments.exchange, routing key payments.new
  -> marks outbox row as published

Consumer
  -> consumes queue payments.new
  -> emulates external gateway: random sleep 2-5s, 90% succeeded / 10% failed
  -> updates payment status and processed_at
  -> sends webhook with retry 1s, 2s, 4s
  -> after 3 processing failures publishes message to payments.dlq through payments.dlx
```

## Структура

```text
app/
  api/v1/payments.py        FastAPI endpoints
  core/                     config, security, logging
  db/models/                SQLAlchemy models
  schemas/payment.py        Pydantic schemas
  services/                 payment, outbox, gateway, webhook logic
  broker/                   RabbitMQ topology and contracts
  main.py                   API app + outbox publisher background task
consumer/main.py            FastStream consumer
alembic/                    migrations
docker-compose.yml
Dockerfile.api
Dockerfile.consumer
```

Миграции разбиты по шагам: сначала базовая таблица платежей, затем поля идемпотентности и webhook, затем outbox и технические поля публикации.

## Запуск

```bash
cp .env.example .env
docker compose up --build
```

`docker-compose` поднимает PostgreSQL, RabbitMQ с management UI, применяет Alembic-миграции через сервис `migrate`, затем запускает `api` и `consumer`.

API: `http://localhost:8000`

RabbitMQ management UI: `http://localhost:15672`, логин/пароль `guest/guest`.

Если нужно применить миграции вручную:

```bash
docker compose run --rm api alembic upgrade head
```

## Тесты

В проект добавлены небольшие pytest-тесты на основные точки: API key, Pydantic validation, payments endpoints и webhook retry.

Локально, если активировано окружение на Python 3.12:

```bash
pytest -q
```

В Docker-окружении:

```bash
docker compose run --rm api pytest -q
```

## Примеры запросов

Создание платежа:

```bash
curl -X POST http://localhost:8000/api/v1/payments \
  -H "Content-Type: application/json" \
  -H "X-API-Key: change-me" \
  -H "Idempotency-Key: order-1001" \
  -d '{
    "amount": "1250.50",
    "currency": "RUB",
    "description": "Test payment",
    "metadata": {"order_id": "1001"},
    "webhook_url": "https://example.com/webhooks/payments"
  }'
```

Повтор с тем же `Idempotency-Key` вернет тот же `payment_id` и не создаст второй платеж:

```bash
curl -X POST http://localhost:8000/api/v1/payments \
  -H "Content-Type: application/json" \
  -H "X-API-Key: change-me" \
  -H "Idempotency-Key: order-1001" \
  -d '{
    "amount": "1250.50",
    "currency": "RUB",
    "description": "Test payment",
    "metadata": {"order_id": "1001"},
    "webhook_url": "https://example.com/webhooks/payments"
  }'
```

Получение платежа:

```bash
curl http://localhost:8000/api/v1/payments/<payment_id> \
  -H "X-API-Key: change-me"
```

## Webhook payload

```json
{
  "payment_id": "8a3c9fef-2dc6-4cbd-b1fc-5f9cc16d9f19",
  "status": "succeeded",
  "amount": "1250.50",
  "currency": "RUB",
  "description": "Test payment",
  "metadata": {"order_id": "1001"},
  "created_at": "2026-04-22T12:00:00Z",
  "processed_at": "2026-04-22T12:00:04Z"
}
```

## Retry и DLQ

Webhook отправляется через async HTTP client `httpx`. Если запрос завершился ошибкой или вернул неуспешный HTTP-статус, выполняется до 3 попыток с экспоненциальной задержкой: `1s`, `2s`, `4s`. После последней ошибки consumer логирует финальный результат, но платеж остается обработанным.

Ошибки обработки сообщения consumer, например временная ошибка БД, ретраятся 3 раза. Если все 3 попытки упали, сообщение публикуется в Dead Letter Queue:

- main exchange: `payments.exchange`
- queue/routing key: `payments.new`
- dead letter exchange: `payments.dlx`
- dead letter queue/routing key: `payments.dlq`

Очередь `payments.new` также объявляется с аргументами `x-dead-letter-exchange` и `x-dead-letter-routing-key`, чтобы DLQ была явно заведена в RabbitMQ.

## Idempotency

`Idempotency-Key` обязателен для `POST /api/v1/payments`.

Защита от дублей сделана двумя уровнями:

- уникальный constraint на `payments.idempotency_key`;
- обработка `IntegrityError`: если параллельный запрос уже создал платеж с таким ключом, API возвращает существующий платеж.

Создание `payment` и записи `outbox` выполняется в одной транзакции. Если транзакция не завершилась, событие не теряется отдельно от платежа и платеж не остается без outbox-записи.

## Допущения

- API key статический и задается через `API_KEY`.
- Outbox publisher запущен как background task внутри API-процесса, чтобы не добавлять лишний сервис.
- Webhook failure после всех retry логируется как финальная ошибка, но не откатывает уже обработанный платеж.
- Consumer безопасен к повторной доставке: если платеж уже не `pending` или у него есть `processed_at`, сообщение пропускается.

## Соответствие ТЗ

- Ровно два API endpoint: `POST /api/v1/payments`, `GET /api/v1/payments/{payment_id}`.
- Используется FastAPI, Pydantic v2, SQLAlchemy async, PostgreSQL, RabbitMQ, FastStream, Alembic, Docker.
- Outbox pattern реализован отдельным publisher loop.
- События публикуются в `payments.new`.
- Consumer эмулирует gateway, обновляет статус и отправляет webhook.
- Webhook retry: 3 попытки с экспоненциальной задержкой.
- DLQ явно заведена и описана.
