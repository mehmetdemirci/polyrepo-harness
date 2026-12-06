---
repo: event-publisher
analyzed_commit: 3fe2c6be4a828c3bb2d056b14d79cc9661c5c51d
analyzed_at: 2026-12-04
role: Worker that relays the MongoDB outbox collection to the RabbitMQ topic exchange ticketing.events, partitioned statically across replicas
publishes: booking.created
consumes:
http: GET /health/live, GET /health/ready
calls:
owns_data:
reads_data: outbox
---
<!-- Front matter lists are comma separated and must match the sections below; query.py answers cross-repo questions from them. -->

# event-publisher

**Role:** Reads pending documents from the `outbox` collection (written by booking-api), publishes them to RabbitMQ with publisher confirms, then deletes them.
**Stack:** .NET 10 worker with ASP.NET Core for health probes, MongoDB.Driver, RabbitMQ.Client, xUnit (README.md:3; src/EventPublisher.Worker/Program.cs).

## Build, run, test
- Test all: `dotnet test` (README.md:108)
- Single test: `dotnet test --filter "FullyQualifiedName~OutboxRelayTests"` (standard xUnit filter; tests in tests/EventPublisher.Tests)
- Run: `REPLICA_INDEX=0 dotnet run --project src/EventPublisher.Worker` (README.md:109). `launchSettings.json` sets `DOTNET_ENVIRONMENT=dev` (localhost services).
- Docker: `Dockerfile` at the repo root. The docker environment uses `appsettings.docker.json`.

## Gotchas for agents
- Delivery is at-least-once. A crash between the broker confirm and the delete republishes the message. Consumers must de-duplicate on AMQP `message-id`, which is `eventId` (src/EventPublisher.Application/OutboxRelay.cs:9-15).
- A pending document is one that is still in the collection. Published documents are deleted, not flagged (src/EventPublisher.Infrastructure/MongoOutboxStore.cs:14).
- A batch stops at the first failed publish so later events of the same key cannot overtake it. A single poison document (missing `eventId` or `type` throws in the mapper) blocks its whole replica slice. The relay logs a warning and retries every tick (OutboxRelay.cs:39-44; src/EventPublisher.Application/OutboxMessageMapper.cs:27-28).
- Replica assignment is static: replica i owns `partition % ReplicaCount == i`. Changing `Outbox:ReplicaCount` or the writer's partition count while documents are pending can reorder events. Drain first (README.md:65-69). `ReplicaCount` must be identical on all replicas.
- The replica index comes from `REPLICA_INDEX`, else the trailing `-N` of the hostname (StatefulSet), else 0 when `ReplicaCount` is 1. Otherwise the process exits with code 1 (src/EventPublisher.Domain/ReplicaAssignment.cs:28-56).
- docker compose `--scale` cannot give each replica an index. Declare one service per replica (README.md:77).
- Ordering is per partition key only (the concert's event id) and per priority, with no global order. Sort is priority DESC, createdAt ASC, `_id` ASC (MongoOutboxStore.cs:21).
- The payload becomes the message body unchanged, as relaxed extended JSON. It must contain only strings and integers (MongoOutboxStore.cs:55-57).
- Backlog alert: an Error log with EventId 5001 `OutboxBacklogAlert` at or above `Outbox:BacklogAlertThreshold`. 0 disables it. `/health/ready` reports Degraded in that state (README.md:54-57).
- Partition computation (`Murmur3_32(partitionKey) % PartitionCount`, default 64) lives in the writer. Confirmed in booking-api (booking-api/src/BookingApi.Application/Partitioning/Partitioner.cs, booking-api/src/BookingApi.Infrastructure/OutboxOptions.cs).
- The full list of event types and payload schemas is not defined here, because `type` is copied from outbox documents. Only `booking.created` appears, as a README example. [TBD: list the types booking-api writes]

## Exposes
- HTTP on port `HEALTH_PORT` (default 8090), probes only (src/EventPublisher.Worker/Program.cs:48-57):
  - `GET /health/live`: tag `live`.
  - `GET /health/ready`: Mongo ping, RabbitMQ connection, outbox-backlog.
- Events published to the durable topic exchange `ticketing.events` (src/EventPublisher.Infrastructure/Options.cs:15; RabbitMqPublisher.cs:64):
  - Routing key = outbox `type`, e.g. `booking.created`.
  - Properties: persistent, `message-id` = eventId, `type` = type, `content-type` application/json.
  - Headers: `x-event-type`, `x-partition` (OutboxMessageMapper.cs:18-19, 36-40).
  - The publisher declares the exchange itself. It does not declare any queues, so consumers bind their own.

## Consumes
- MongoDB: database `ticketing`, collection `outbox` (MongoOutboxStore.cs:32).
- RabbitMQ broker: publish only, with confirm timeout `ConfirmTimeoutSeconds` (default 5). A nack or timeout resets the channel (RabbitMqPublisher.cs:34-41).
- No calls to other workspace services. No queues consumed.

## Data
- Writes (delete only): `outbox`. The document shape is `{_id, eventId, type, partitionKey, partition, priority, payload, createdAt}` and the owner and writer is booking-api (MongoOutboxStore.cs:26-28).
- Reads: `outbox`, filtered by `partition $mod [count, index]`.
- Creates the index `{partition:1, priority:-1, createdAt:1}` on startup via `InitializeAsync` (MongoOutboxStore.cs:36).
- Front matter lists `outbox` under `reads_data`, and `owns_data` is empty because booking-api owns the collection.

## Configuration
Setting names only. Environment variables override any key, with `__` for nesting.
- `REPLICA_INDEX`, `HEALTH_PORT`, `DOTNET_ENVIRONMENT`
- `Outbox__ReplicaCount`, `Outbox__BatchSize`, `Outbox__PollInterval`, `Outbox__MaxBackoff`, `Outbox__BacklogCheckInterval`, `Outbox__BacklogAlertThreshold` (src/EventPublisher.Application/RelayOptions.cs)
- `Mongo__ConnectionString`, `Mongo__Database`
- `RabbitMq__Uri`, `RabbitMq__Exchange`, `RabbitMq__ConfirmTimeoutSeconds`
- Per-environment files: src/EventPublisher.Worker/appsettings.json, appsettings.dev.json, appsettings.docker.json. The default RabbitMQ URI in `Options.cs` embeds a guest credential, which is `<secret>`.

## Entry points
- src/EventPublisher.Worker/Program.cs
- src/EventPublisher.Worker/OutboxRelayWorker.cs
- src/EventPublisher.Worker/BacklogMonitorWorker.cs
- src/EventPublisher.Application/OutboxRelay.cs
- src/EventPublisher.Infrastructure/ServiceCollectionExtensions.cs
