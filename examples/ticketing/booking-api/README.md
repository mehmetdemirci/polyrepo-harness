# booking-api

.NET 10 / ASP.NET Core minimal API that owns **events** (concerts with seat capacity) and **bookings**.
Every successful booking also writes a `booking.created` integration event to a MongoDB **outbox**
in the same transaction (transactional outbox pattern), to be relayed to the message broker asynchronously.

## Layout

Clean architecture: `Api → Application → Domain`, `Infrastructure → Application`; the Api host
references Infrastructure only to compose it.

| Project | Responsibility |
|---|---|
| `src/BookingApi.Domain` | `Event`, `Booking`, domain exceptions (no package references) |
| `src/BookingApi.Application` | `BookingService`, repository/transaction/outbox ports, `booking.created` contract, `OutboxMessage`, write-time `Partitioning` |
| `src/BookingApi.Infrastructure` | MongoDB.Driver repositories, `IClientSessionHandle` transaction runner, outbox writer, options binding, indexes + seed data, DI registration |
| `src/BookingApi.Api` | Minimal API endpoints, problem-details error mapping, `X-Request-Id` + access log |
| `tests/BookingApi.Tests` | xUnit tests with fake repositories (no database needed) |

## HTTP API (port 8001)

| Method | Path | Notes |
|---|---|---|
| GET | `/events` | All events, ordered by start time |
| GET | `/events/{id}` | 404 if unknown |
| POST | `/bookings` | Body `{ "eventId", "email", "quantity" }` → 201 booking. 400 validation (quantity 1–10, valid email), 404 unknown event, 409 not enough seats |
| GET | `/bookings?email=` | Bookings of an email, newest first |
| GET | `/healthz` | Liveness |

Errors are RFC 7807 problem details (`application/problem+json`); validation errors carry `errors.{field}`.

## What `POST /bookings` does

One MongoDB multi-document transaction (requires a replica set):

1. `events.updateOne({_id, availableSeats: {$gte: qty}}, {$inc: {availableSeats: -qty}})` – no match → 404 or 409.
2. Insert the booking into `bookings`.
3. Insert an outbox document into `outbox`:

```json
{
  "_id": ObjectId, "eventId": "<uuid: message id>", "type": "booking.created",
  "partitionKey": "<concert event id>", "partition": 0..63, "priority": 0,
  "payload": { "bookingId", "eventId", "email", "quantity", "bookedAt" },
  "createdAt": ISODate
}
```

## Publishes

* `booking.created` – written to the `outbox` collection; the payload is defined in
  `src/BookingApi.Application/Contracts/BookingCreated.cs`. Note: the outbox `eventId` is the
  *message* id; `payload.eventId` is the *concert* id.

## Write-time partitioning

`src/BookingApi.Application/Partitioning/` is a small reusable partitioner:

```csharp
PartitionerBuilder.For<string>()
    .WithPartitionCount(64)
    .WithHash(HashFunctions.Murmur3_32)
    .WithPartitionKey<BookingCreated>(e => e.EventId)   // optional key-selector decorator
    .Build();
```

MurmurHash3 x86 32-bit (seed 0) over the key bytes (string: UTF-8, Guid: big-endian, int: little-endian);
`partition = hash % PartitionCount`. The key is the concert id, so all bookings of one concert share a
partition, and a relay that processes each partition sequentially preserves per-concert order.
Never use `string.GetHashCode()` for this: it is randomized per process.

## Configuration

`DOTNET_ENVIRONMENT` picks the environment file on top of `appsettings.json`: `dev` (set by
`Properties/launchSettings.json` for `dotnet run`, services on localhost) or `docker` (set by docker
compose, container host names). Environment variables override any key (`__` for nesting).

| Key (env) | Default | |
|---|---|---|
| `PORT` | `8001` | HTTP port |
| `Mongo__ConnectionString` | `appsettings.<env>.json`: `dev` localhost, `docker` `mongo:27017` | must be a replica set |
| `Mongo__Database` | `ticketing` | also holds the `outbox` collection |
| `Outbox__PartitionCount` | `64` | changing it re-maps keys; drain the outbox first |

## Run

```bash
dotnet test
dotnet run --project src/BookingApi.Api      # needs a MongoDB replica set
```

The demo events in `src/BookingApi.Infrastructure/Seed/events.json` (61 concerts, a few nearly sold out) are seeded on startup when the `events` collection is empty.
