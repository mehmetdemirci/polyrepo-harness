---
repo: event-publisher
analyzed_commit: 7db29fecc71953eebd296f9756169480cfed4b38
analyzed_at: 2026-12-05
role: Relays the MongoDB outbox to RabbitMQ topic exchange ticketing.events, partitioned across static replicas
publishes: booking.created
consumes:
http: GET /health/live, GET /health/ready
calls:
owns_data:
reads_data: outbox
---
<!-- Front matter lists are comma separated and must match the sections below; query.py answers cross-repo questions from them. -->

# event-publisher

**Role:** Worker that reads pending documents from the Mongo `outbox` collection, publishes each to RabbitMQ with confirms, then deletes it.
**Stack:** .NET 10 worker (ASP.NET Core host for health only), MongoDB.Driver, RabbitMQ.Client, xUnit (README.md:3).

## Build, run, test
- Test all: `dotnet test`
- Single test: `dotnet test --filter "FullyQualifiedName~OutboxRelayTests"` (tests in `tests/EventPublisher.Tests/`)
- Run: `REPLICA_INDEX=0 dotnet run --project src/EventPublisher.Worker` (README.md:107-110)
- Container: `Dockerfile`; env file chosen by `DOTNET_ENVIRONMENT` (`dev`, `docker`).

## Gotchas for agents
- Delivery is at-least-once: crash between broker ack and delete republishes (`src/EventPublisher.Application/OutboxRelay.cs:10-14`). Consumers must dedupe on AMQP `message-id` = outbox `eventId`.
- Batch stops at first failure to keep per-key order; failed doc is retried first (`OutboxRelay.cs:39-44`). One poison doc (missing eventId/type throws in `OutboxMessageMapper.cs:27-28`) blocks its whole replica slice. [TBD] no dead-letter/skip logic seen.
- Static assignment: replica `i` of `n` reads `partition $mod [n, i]` (`MongoOutboxStore.cs:18-19`). Changing `Outbox:ReplicaCount` or the writer's partition count with pending docs can break ordering; drain first (README.md:65-69).
- Startup exits with code 1 if `REPLICA_INDEX` is missing (ReplicaCount>1) or out of range; index falls back to hostname ordinal (`Program.cs:18-30`).
- Documents are deleted after publish, so collection = pending only. Backlog alert is Error log EventId 5001 `OutboxBacklogAlert` (README.md:54-57).
- Outbox writer is booking-api (`MongoOutboxStore.cs:28` comment); it must set `partition` = Murmur3_32(partitionKey) % 64 (README.md:35). Confirmed: booking-api sets `partition` via `PartitionerBuilder` (64, Murmur3_32) (`booking-api/src/BookingApi.Infrastructure/ServiceCollectionExtensions.cs:20-23`).
- Ordering only per partition key (concert id); no global order.
- Publisher is not thread-safe; sequential loop by design (`RabbitMqPublisher.cs:11`). `mandatory: false`, so unroutable messages are silently dropped by the broker after ack (`RabbitMqPublisher.cs:36`).
- docker compose: `--scale` can't assign indexes; one service per replica (README.md:77-78).

## Exposes
- HTTP (port `HEALTH_PORT`, default 8090): `GET /health/live`, `GET /health/ready` (mongo, rabbitmq, outbox-backlog; Degraded at threshold) (`src/EventPublisher.Worker/Program.cs:48-57`).
- Events: exchange `ticketing.events` (topic, durable), routing key = outbox `type` (e.g. `booking.created`), persistent, headers `x-event-type`, `x-partition`, JSON body = outbox `payload` (`src/EventPublisher.Application/OutboxMessageMapper.cs:25-42`). The full set of types is whatever booking-api writes. [TBD] enumerate in booking-api.

## Consumes
- MongoDB `outbox` collection (read + delete) (`src/EventPublisher.Infrastructure/MongoOutboxStore.cs`).
- RabbitMQ: publish only; declares the exchange on connect (`RabbitMqPublisher.cs:64`).
- No HTTP calls to other services.

## Data
- Reads and deletes in `outbox` (db `ticketing`), written by booking-api. Creates index `{partition:1, priority:-1, createdAt:1}` at init (`MongoOutboxStore.cs:36-37`).
- Doc shape: `_id, eventId, type, partitionKey, partition, priority, payload, createdAt` (`MongoOutboxStore.cs:28`).
- Ownership: outbox is written by booking-api, so it is not listed as owned here.

## Configuration
`REPLICA_INDEX`, `HEALTH_PORT`, `DOTNET_ENVIRONMENT`, `Outbox:ReplicaCount`, `Outbox:BatchSize`, `Outbox:PollInterval`, `Outbox:MaxBackoff`, `Outbox:BacklogCheckInterval`, `Outbox:BacklogAlertThreshold`, `Mongo:ConnectionString`, `Mongo:Database`, `RabbitMq:Uri`, `RabbitMq:Exchange`, `RabbitMq:ConfirmTimeoutSeconds` (`src/EventPublisher.Worker/appsettings.json`; env override with `__`).

## Entry points
- `src/EventPublisher.Worker/Program.cs`
- `src/EventPublisher.Worker/OutboxRelayWorker.cs`
- `src/EventPublisher.Worker/BacklogMonitorWorker.cs`
- `src/EventPublisher.Infrastructure/ServiceCollectionExtensions.cs`
