---
repo: notification-service
analyzed_commit: 87bc3890636d6c9aa796f0b6a04a68e14854f580
analyzed_at: 2026-12-09
role: Consumes booking.created and stores a confirmation notification per message in MongoDB; serves them via a read API
publishes:
consumes: booking.created
http: GET /notifications, GET /healthz
calls:
owns_data: notifications
reads_data:
---
<!-- Front matter lists are comma separated and must match the sections below; query.py answers cross-repo questions from them. -->

# notification-service

**Role:** Worker host turns `booking.created` events into stored notifications; Api host exposes them read-only.
**Stack:** .NET 10 (`Dockerfile:2`), MongoDB.Driver, RabbitMQ.Client, xUnit tests.

## Build, run, test
- Test all: `dotnet test` (`README.md:73`)
- Single test: `dotnet test --filter "FullyQualifiedName~BookingCreatedHandlerTests"` (tests in `tests/NotificationService.Tests/BookingCreatedHandlerTests.cs`)
- Run: `dotnet run --project src/NotificationService.Worker` and `dotnet run --project src/NotificationService.Api` (`README.md:74-75`)
- Images: `docker build --target api -t notification-api .` / `--target worker -t notification-worker .` (`Dockerfile:17,25`). `dotnet test` runs inside the image build (`Dockerfile:13`), so failing tests fail the build.
- Compose services: `notification-api` (target `api`, `PORT=8081`) and `notification-worker` (target `worker`) (`polyrepo/docker-compose.yml:78,87`).

## Gotchas for agents
- Two hosts, one repo: Api has no RabbitMQ, Worker has no HTTP (`src/NotificationService.Api/Program.cs:4`, `Dockerfile:1`).
- Idempotency key is the AMQP `message-id`, stored in field `eventId` with a unique index (`src/NotificationService.Infrastructure/MongoNotificationRepository.cs:29`; `src/NotificationService.Application/BookingCreatedHandler.cs:47-48`). Misleading: the payload's `eventId` is the concert/event id (`src/NotificationService.Application/Contracts/BookingCreated.cs:11`), not this field. The publisher must set `message-id` or the message is dead-lettered.
- Outcomes: bad JSON, missing fields, `quantity < 1` or missing message-id means nack without requeue, so the message goes to the DLQ (`BookingCreatedHandler.cs:23-45`, `src/NotificationService.Infrastructure/RabbitMqConsumer.cs:60-61`). Any other exception means nack with requeue after a 1s delay, which can loop forever while Mongo is down (`RabbitMqConsumer.cs:65-71`).
- Worker declares the `ticketing.events` topic exchange, the queue, the DLX and the DLQ itself (`RabbitMqConsumer.cs:79-95`). Changing queue arguments on an existing broker will fail with PRECONDITION_FAILED (standard RabbitMQ behaviour, not tested here).
- Worker creates the Mongo indexes at startup (`RabbitMqConsumer.cs:27`). The Api does not, so the Api alone against an empty DB has no index.
- `GET /notifications` lowercases and trims `email` and matches it exactly (`src/NotificationService.Api/Program.cs:19`), but the Worker stores `evt.Email` unnormalized (`src/NotificationService.Domain/Notification.cs:13`, `BookingCreatedHandler.cs:48`), so mixed-case emails would never match. Today's writer, booking-api, lowercases and trims emails before the outbox (`booking-api/src/BookingApi.Application/Services/BookingService.cs:94`); normalize on the write side before adding another producer.
- No notification is actually sent: the service only persists a record with a message text (`Notification.cs:15`). [TBD: no email/SMS sender found in the code; confirm none is planned elsewhere.]
- `bookedAt` is in the payload contract but unused and never validated (`BookingCreated.cs:14`).
- Consumer connect retries forever with backoff capped at 15s (`RabbitMqConsumer.cs:36-47`).

## Exposes
- `GET /notifications?email=` returns notifications for the email, newest first. 400 if `email` is empty (`src/NotificationService.Api/Program.cs:17-23`).
- `GET /healthz` (`src/NotificationService.Api/Program.cs:15`)
- Publishes no events.

## Consumes
- RabbitMQ topic exchange `ticketing.events`, routing key `booking.created`, queue `notifications.booking-created` (durable, manual ack, prefetch 10), DLX `notifications.dlx`, DLQ `notifications.booking-created.dlq` (`src/NotificationService.Infrastructure/Options.cs:14,18-26`).
- Payload `{bookingId, eventId, email, quantity, bookedAt}` (`src/NotificationService.Application/Contracts/BookingCreated.cs`). Producer: booking-api writes it to its outbox (`booking-api/src/BookingApi.Application/Contracts/BookingCreated.cs`); event-publisher publishes it with `message-id` = outbox `eventId` (`event-publisher/src/EventPublisher.Application/OutboxMessageMapper.cs:32`).
- No HTTP calls to other services.

## Data
- MongoDB database `notifications` (default), collection `notifications`, owned and written by this service (`src/NotificationService.Infrastructure/MongoNotificationRepository.cs:21`, `Options.cs:7`). Fields: eventId (message id), bookingId, email, message, createdAt. Indexes: unique `eventId`; `email` asc plus `createdAt` desc (`MongoNotificationRepository.cs:29-32`).
- Reads only its own collection.

## Configuration
`PORT` (Api, default 8081), `DOTNET_ENVIRONMENT` (dev/docker selects `appsettings.<env>.json`, `README.md:59`), `Mongo__ConnectionString`, `Mongo__Database`, `RabbitMq__Uri`, `RabbitMq__PrefetchCount` (`src/NotificationService.Infrastructure/Options.cs`). Defaults hold localhost guest credentials; do not copy them.

## Entry points
- `src/NotificationService.Api/Program.cs`
- `src/NotificationService.Worker/Program.cs`
- `src/NotificationService.Infrastructure/RabbitMqConsumer.cs`
- `src/NotificationService.Infrastructure/ServiceCollectionExtensions.cs`
- `src/NotificationService.Application/BookingCreatedHandler.cs`
