# notification-service

.NET 10 service that turns `booking.created` events into confirmation notifications (stored in MongoDB)
and serves them through a small read API. One repo, two hosts, two images:

| Host | Image (`Dockerfile` target) | Does |
|---|---|---|
| `src/NotificationService.Worker` | `worker` (Worker SDK, no HTTP) | Consumes `booking.created` from RabbitMQ and stores one notification per booking |
| `src/NotificationService.Api` | `api` (port 8081) | `GET /notifications?email=`, `GET /healthz`; reads MongoDB only, no RabbitMQ |

They share Domain, Application and Infrastructure, and scale apart: more Worker replicas for a backlog, more
Api replicas for reads.

## Layout

Clean architecture: `Api / Worker → Application → Domain`, `Infrastructure → Application`; each host
references Infrastructure only to compose it.

| Project | Responsibility |
|---|---|
| `src/NotificationService.Domain` | `Notification` (no package references) |
| `src/NotificationService.Application` | `BookingCreatedHandler`, the `BookingCreated` contract, `INotificationRepository` port |
| `src/NotificationService.Infrastructure` | MongoDB repository (`AddNotificationStore`), RabbitMQ consumer and topology (`AddBookingCreatedConsumer`), options binding |
| `src/NotificationService.Api` | Read host: `Program`, `GET /notifications`, `GET /healthz` |
| `src/NotificationService.Worker` | Consumer host: `Program` |
| `tests/NotificationService.Tests` | xUnit tests with an in-memory repository |

## Consumes (Worker)

| | |
|---|---|
| Exchange | `ticketing.events` (topic, durable) |
| Queue | `notifications.booking-created` (durable), bound with routing key `booking.created` |
| Dead letters | `x-dead-letter-exchange: notifications.dlx` → queue `notifications.booking-created.dlq` |
| Mode | manual ack, prefetch 10 |

The payload type is `src/NotificationService.Application/Contracts/BookingCreated.cs`
(`bookingId`, `eventId`, `email`, `quantity`, `bookedAt`).

Handling (`BookingCreatedHandler`):

* **Idempotent** by the AMQP `message-id` (the outbox `eventId`): stored as `notifications.eventId` with a
  unique index. A duplicate delivery is acked and skipped, so at-least-once delivery is safe.
* Bad JSON / missing fields / missing message-id → `nack` without requeue → dead-letter queue.
* Unexpected errors (e.g. MongoDB down) → `nack` with requeue.

Stored document: `{ eventId, bookingId, email, message, createdAt }` in database `notifications`.

## HTTP API (Api, port 8081)

| Method | Path | |
|---|---|---|
| GET | `/notifications?email=` | Notifications for an email, newest first |
| GET | `/healthz` | Liveness |

## Configuration

`DOTNET_ENVIRONMENT` picks the environment file on top of `appsettings.json`: `dev` (set by
`Properties/launchSettings.json` for `dotnet run`, services on localhost) or `docker` (set by docker
compose, container host names). Environment variables override any key (`__` for nesting).

| Key (env) | Host | Default |
|---|---|---|
| `PORT` | Api | `8081` |
| `Mongo__ConnectionString` | both | `appsettings.<env>.json` |
| `Mongo__Database` | both | `notifications` |
| `RabbitMq__Uri` | Worker | `appsettings.<env>.json` |
| `RabbitMq__PrefetchCount` | Worker | `10` |

## Run

```bash
dotnet test
dotnet run --project src/NotificationService.Worker
dotnet run --project src/NotificationService.Api
docker build --target api -t notification-api .
docker build --target worker -t notification-worker .
```
