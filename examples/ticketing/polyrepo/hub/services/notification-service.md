---
repo: notification-service
analyzed_commit: 2405dd10accd7faf8f784a358fa439f9fbead0d1
analyzed_at: 2026-12-05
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
- Test all: `dotnet test` (`README.md`)
- Single test: `dotnet test --filter "FullyQualifiedName~BookingCreatedHandlerTests"` (tests in `tests/NotificationService.Tests/BookingCreatedHandlerTests.cs`)
- Run: `dotnet run --project src/NotificationService.Worker` and `dotnet run --project src/NotificationService.Api`
- Images: `docker build --target api -t notification-api .` / `--target worker -t notification-worker .` (`Dockerfile:17,25`). `dotnet test` runs inside the image build (`Dockerfile:13`), so failing tests fail the build.

## Gotchas for agents
- Two hosts, one repo: Api has no RabbitMQ, Worker has no HTTP (`src/NotificationService.Api/Program.cs:4`, `src/NotificationService.Worker/Program.cs:4`).
- Idempotency key is the AMQP `message-id` (outbox event id), stored in field `eventId` with a unique index (`src/NotificationService.Infrastructure/MongoNotificationRepository.cs:29`; `src/NotificationService.Application/BookingCreatedHandler.cs:47`). Misleading: the payload's `eventId` is the concert/event id (`Contracts/BookingCreated.cs:11`), not this field. The publisher must set `message-id` or messages are dead-lettered.
- Outcomes: bad JSON, missing fields, `quantity < 1` or missing message-id means nack without requeue, so the message goes to the DLQ. Any other exception means nack with requeue after a 1s delay, which can loop forever while Mongo is down (`RabbitMqConsumer.cs:57-71`).
- Worker declares the `ticketing.events` topic exchange, the queue, the DLX and the DLQ itself (`RabbitMqConsumer.cs:79-95`). Changing queue arguments on an existing broker will fail with a PRECONDITION_FAILED error.
- Worker creates the Mongo indexes at startup (`RabbitMqConsumer.cs:27`). The Api does not, so the Api alone against an empty DB has no index.
- `GET /notifications` lowercases and trims `email` and matches it exactly, so stored emails are assumed to be lowercase. Worker stores `evt.Email` unnormalized (`BookingCreatedHandler.cs:48`), so mixed-case emails would never match. [TBD: confirm whether `Notification.BookingConfirmed` in `src/NotificationService.Domain/Notification.cs` lowercases.]
- No notification is actually sent: the service only persists the record. [TBD: no email/SMS sender found in the code.]
- `BookedAt` is parsed as a string and never validated.

## Exposes
- `GET /notifications?email=` returns notifications for the email, newest first. 400 if `email` is empty (`src/NotificationService.Api/Program.cs:17`).
- `GET /healthz` (`src/NotificationService.Api/Program.cs:15`)
- Publishes no events.

## Consumes
- RabbitMQ topic exchange `ticketing.events`, routing key `booking.created`, queue `notifications.booking-created` (durable, manual ack, prefetch 10), DLX `notifications.dlx`, DLQ `notifications.booking-created.dlq` (`src/NotificationService.Infrastructure/Options.cs:18-26`).
- Payload `{bookingId, eventId, email, quantity, bookedAt}` (`src/NotificationService.Application/Contracts/BookingCreated.cs`). Publisher: event-publisher relays it from booking-api's outbox (`event-publisher/src/EventPublisher.Application/OutboxMessageMapper.cs:22-32`).
- No HTTP calls to other services.

## Data
- MongoDB database `notifications` (default), collection `notifications`, owned and written by this service (`MongoNotificationRepository.cs:21`). Fields: eventId (message id), bookingId, email, message, createdAt. Indexes: unique `eventId`; `email` asc plus `createdAt` desc.
- Reads only its own collection.

## Configuration
`PORT` (Api, default 8081), `DOTNET_ENVIRONMENT` (dev/docker selects `appsettings.<env>.json`), `Mongo__ConnectionString`, `Mongo__Database`, `RabbitMq__Uri`, `RabbitMq__PrefetchCount` (`src/NotificationService.Infrastructure/Options.cs`). Defaults hold localhost guest credentials; do not copy them.

## Entry points
- `src/NotificationService.Api/Program.cs`
- `src/NotificationService.Worker/Program.cs`
- `src/NotificationService.Infrastructure/RabbitMqConsumer.cs`
- `src/NotificationService.Infrastructure/ServiceCollectionExtensions.cs`
- `src/NotificationService.Application/BookingCreatedHandler.cs`
