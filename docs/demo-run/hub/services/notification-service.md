---
repo: notification-service
analyzed_commit: ccfc660090fbf54c8fef476b4d967bd79e74a8e2
analyzed_at: 2026-12-04
role: Consumes booking.created events into stored confirmation notifications and serves them via a read API
publishes:
consumes: booking.created
http: GET /notifications, GET /healthz
calls:
owns_data: notifications
reads_data:
---
<!-- Front matter lists are comma separated and must match the sections below; query.py answers cross-repo questions from them. -->

# notification-service

**Role:** Worker host stores one notification per `booking.created` message; Api host serves them by email.
**Stack:** C# / .NET 10 (`net10.0`), ASP.NET minimal API, RabbitMQ.Client, MongoDB.Driver, xUnit (`src/NotificationService.Api/NotificationService.Api.csproj:3`).

## Build, run, test
- Test: `dotnet test` (README.md:73). Single test: `dotnet test --filter "FullyQualifiedName~BookingCreatedHandlerTests"` (tests in `tests/NotificationService.Tests/BookingCreatedHandlerTests.cs`).
- Run: `dotnet run --project src/NotificationService.Worker` and `dotnet run --project src/NotificationService.Api`.
- Images: `docker build --target api -t notification-api .` and `--target worker` (Dockerfile:17,25). Tests run inside the image build (Dockerfile:13), so a failing test fails the build.
- CI: none found in repo [TBD: pipeline may live outside this repo].

## Gotchas for agents
- One repo, two deployables (Api and Worker) sharing Domain/Application/Infrastructure. Api has no RabbitMQ; Worker has no HTTP (`src/NotificationService.Api/Program.cs:4`, `src/NotificationService.Worker/Program.cs:4`).
- Idempotency key is the AMQP `message-id` (publisher's outbox event id), stored in the field named `eventId` with a unique index (`src/NotificationService.Infrastructure/MongoNotificationRepository.cs:29`). The `eventId` in the JSON payload is the concert/event id, a different thing (`src/NotificationService.Application/Contracts/BookingCreated.cs:11`). Publishers must set `message-id` or the message is dead-lettered.
- Outcomes (`src/NotificationService.Application/BookingCreatedHandler.cs`): bad JSON, missing bookingId/eventId/email, quantity < 1 or no message-id → nack without requeue → DLQ. Duplicate → ack. Any other exception (e.g. MongoDB down) → nack with requeue after a 1s delay (`src/NotificationService.Infrastructure/RabbitMqConsumer.cs:65-70`), so a poison message that throws repeatedly loops forever.
- Worker declares the exchange, queue, DLX and DLQ itself on startup (`RabbitMqConsumer.cs:79`). Changing queue arguments of the existing queue will fail redeclaration in a live broker.
- `GET /notifications` lowercases and trims `email`; the Worker does not normalise email on write, so mixed-case emails stored by the Worker will not match booking-api lowercases and trims email before writing the booking (booking-api/src/BookingApi.Application/Services/BookingService.cs:94)..
- `bookedAt` is in the contract but is not stored; `createdAt` is the consumer clock.
- Worker retries RabbitMQ connection forever with backoff capped at 15s (`RabbitMqConsumer.cs:36-47`).

## Exposes
- `GET /notifications?email=` newest first; 400 if email is empty (`src/NotificationService.Api/Program.cs:17`).
- `GET /healthz` returns `{status:"ok"}` (`src/NotificationService.Api/Program.cs:15`).
- Publishes no events.

## Consumes
- RabbitMQ topic exchange `ticketing.events` (durable), routing key `booking.created`, queue `notifications.booking-created`, manual ack, prefetch 10 default (`src/NotificationService.Infrastructure/Options.cs:18-26`).
- Dead letters: exchange `notifications.dlx` (direct) → queue `notifications.booking-created.dlq` (`RabbitMqConsumer.cs:81-94`).
- Payload `{bookingId, eventId, email, quantity, bookedAt}` (`Contracts/BookingCreated.cs`). Produced by booking-api (outbox) and relayed by event-publisher.
- No HTTP calls to other services.

## Data
- MongoDB database `notifications` (default), collection `notifications`, owned and written here. Fields: `eventId`, `bookingId`, `email`, `message`, `createdAt` (`MongoNotificationRepository.cs:9-17`).
- Indexes: unique `eventId`; `email` asc + `createdAt` desc, created by the Worker at startup (`MongoNotificationRepository.cs:24`). The Api never creates them.

## Configuration
`DOTNET_ENVIRONMENT` (`dev` or `docker`, selects `appsettings.<env>.json`), `PORT` (Api, 8081), `Mongo__ConnectionString`, `Mongo__Database`, `RabbitMq__Uri`, `RabbitMq__PrefetchCount` (`src/NotificationService.Infrastructure/Options.cs`, README.md:62). Values hold credentials: `<secret>`.

## Entry points
- `src/NotificationService.Worker/Program.cs`
- `src/NotificationService.Api/Program.cs`
- `src/NotificationService.Infrastructure/RabbitMqConsumer.cs`
- `src/NotificationService.Infrastructure/ServiceCollectionExtensions.cs`
- `src/NotificationService.Application/BookingCreatedHandler.cs`
