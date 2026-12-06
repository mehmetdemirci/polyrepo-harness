# event-publisher

.NET 10 worker that relays a transactional **outbox** (MongoDB collection `outbox` in database
`ticketing`) to RabbitMQ. It is horizontally scalable through **static
partition-to-replica assignment**.

## Layout

Clean architecture: `Worker → Application → Domain`, `Infrastructure → Application`; the Worker host
references Infrastructure only to compose it.

| Project | Responsibility |
|---|---|
| `src/EventPublisher.Domain` | `OutboxRecord`, ordering rules, static replica/partition assignment (no package references) |
| `src/EventPublisher.Application` | `OutboxRelay` (relay one batch), `BacklogMonitor`, ports `IOutboxStore` / `IMessagePublisher`, outbox → AMQP message mapping, `RelayOptions` |
| `src/EventPublisher.Infrastructure` | MongoDB outbox store and query, RabbitMQ publisher, Mongo/RabbitMQ health checks, options binding, DI registration |
| `src/EventPublisher.Worker` | `Program`, hosted relay and backlog loops, backlog health check, `/health/*` endpoints |
| `tests/EventPublisher.Tests` | xUnit tests with an in-memory outbox and publisher |

## Publishes

To topic exchange `ticketing.events` (durable), with publisher confirms:

| AMQP field | Value |
|---|---|
| routing key | outbox `type` (e.g. `booking.created`) |
| `message-id` | outbox `eventId` (UUID) – consumers de-duplicate on it |
| `type` | outbox `type` |
| headers | `x-event-type` = type, `x-partition` = partition |
| delivery mode | persistent |
| body | outbox `payload` as JSON |

## Scaling story

**Write side.** Each outbox document carries `partition = Murmur3_32(partitionKey) % PartitionCount`
(default 64). The partition key is the aggregate – the concert's event id – so one concert always maps to one partition.

**Read side (this service).** Replica `i` of `n` (`Outbox:ReplicaCount`) reads only its slice:

```text
db.outbox.find({ partition: { $mod: [n, i] } })
         .sort({ priority: -1, createdAt: 1, _id: 1 })
         .limit(<BatchSize>)                // index: { partition: 1, priority: -1, createdAt: 1 }
```

* **Priority, then age.** Documents with a higher `priority` go first; within a priority, oldest first.
* **Delete after confirm.** A document is deleted only after RabbitMQ acked the publish. Keeping only
  pending documents keeps the collection and its index small, so the read query and backlog count stay
  cheap however much traffic has gone through. (Alternative: set `publishedAt` and add a TTL index – this
  keeps an audit trail but every read has to skip published rows and the index grows with traffic; the
  demo prefers a small hot set.)
* **Stop at first failure.** A batch stops at the first failed publish and is retried on the next tick,
  so a later event of a key never overtakes an earlier one.
* **Backlog alert per replica.** Every `Outbox:BacklogCheckInterval` each replica counts its pending
  documents and logs `Outbox backlog replica=… pending=…` (Information). At or above
  `Outbox:BacklogAlertThreshold` it logs an **Error with EventId 5001 `OutboxBacklogAlert`** – key your
  log alerts on that id. The last count is in `/health/ready` (`checks.outbox-backlog.data.pending`).

**Ordering guarantees.** Per partition key (per concert), events are published in creation order
(within the same priority) because a key → one partition → one replica → one sequential loop.
There is **no global order** across keys or replicas. Delivery is **at-least-once**: a crash after the
broker confirm but before the delete republishes the message, so consumers must be idempotent
(for example, de-duplicate on the message id).

**How to scale.**

1. Drain first: stop all event-publisher replicas briefly, or wait until every replica's backlog is 0.
   Assignment is static, so changing `ReplicaCount` (or the writer's partition count) while documents
   are pending could let two replicas publish keys of the same partition out of order.
2. Set `Outbox:ReplicaCount` to N (in `appsettings.<env>.json`, or `Outbox__ReplicaCount`) on **all** replicas and start replicas with `REPLICA_INDEX` 0..N-1.
3. Kubernetes: run a StatefulSet with N replicas. Pods are named `event-publisher-0..N-1`; when
   `REPLICA_INDEX` is unset the index is parsed from the hostname's trailing ordinal
   (`event-publisher-2` → 2).

The process fails fast on start when the index is missing (with `ReplicaCount > 1`) or outside `[0, ReplicaCount)`.

docker compose cannot assign per-replica indexes with `--scale`; declare one service per replica instead
(e.g. `event-publisher-0` and `event-publisher-1` with `REPLICA_INDEX` 0/1 and `Outbox:ReplicaCount` 2 from `appsettings.docker.json`).

## Health (port 8090)

* `GET /health/live` – process is up.
* `GET /health/ready` – MongoDB ping, RabbitMQ connection, and the last outbox backlog count
  (`Degraded` when the backlog is at or above the alert threshold).

## Configuration

`DOTNET_ENVIRONMENT` picks the environment file on top of `appsettings.json`: `dev` (set by
`Properties/launchSettings.json` for `dotnet run`, services on localhost) or `docker` (set by docker
compose, container host names). Environment variables override any key (`__` for nesting).

| Key (env) | Default | |
|---|---|---|
| `REPLICA_INDEX` | from hostname ordinal, else 0 when ReplicaCount=1 | this replica's index |
| `Outbox__ReplicaCount` | `1` (`docker`: `2`) | same on every replica |
| `Outbox__BatchSize` | `50` | documents per read |
| `Outbox__PollInterval` | `00:00:01` | timer tick; full batches are drained immediately |
| `Outbox__MaxBackoff` | `00:00:30` | cap of the exponential backoff after failures |
| `Outbox__BacklogCheckInterval` | `00:00:15` | |
| `Outbox__BacklogAlertThreshold` | `1000` | 0 disables the alert |
| `Mongo__ConnectionString` / `Mongo__Database` | `appsettings.<env>.json` / `ticketing` | database with the `outbox` collection |
| `RabbitMq__Uri` / `RabbitMq__Exchange` | `appsettings.<env>.json` / `ticketing.events` | |
| `HEALTH_PORT` | `8090` | |

## Run

```bash
dotnet test
REPLICA_INDEX=0 dotnet run --project src/EventPublisher.Worker
```
