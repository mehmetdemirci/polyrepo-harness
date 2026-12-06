---
repo: booking-api
analyzed_commit: 47e5182d1a878cee67feb57d6cfabb73a0b25051
analyzed_at: 2026-12-04
role: HTTP API owning events and bookings; writes booking.created integration events to a MongoDB outbox in the same transaction; bookings can be cancelled, releasing seats
publishes: booking.created
consumes:
http: GET /healthz, GET /events, GET /events/{id}, POST /bookings, POST /bookings/{id}/cancel, GET /bookings
calls:
owns_data: events, bookings, outbox
reads_data:
---
<!-- Front matter lists are comma separated and must match the sections below; query.py answers cross-repo questions from them. -->

# booking-api

**Role:** Owns concerts (events with seat capacity) and bookings; each booking atomically reserves seats, stores the booking and writes a `booking.created` outbox document. A booking can be cancelled, which returns its seats in one transaction.
**Stack:** C# / .NET 10, ASP.NET Core minimal API, MongoDB.Driver, xUnit (README.md:3; src/BookingApi.Api/BookingApi.Api.csproj).

## Build, run, test
- Test (no DB needed, fakes): `dotnet test` (README.md:88)
- Single test: `dotnet test --filter "FullyQualifiedName~BookingServiceTests"` (standard xUnit filter; tests in tests/BookingApi.Tests/)
- Run: `dotnet run --project src/BookingApi.Api` (needs a MongoDB replica set; README.md:89)
- Docker: `Dockerfile` at repo root; env `docker` is set by compose outside this repo [TBD: compose file location].
- Default port 8001 (src/BookingApi.Api/Program.cs:7).

## Gotchas for agents
- Outbox `eventId` is the MESSAGE id; `payload.eventId` is the CONCERT id (README.md:51-53; src/BookingApi.Application/Services/BookingService.cs:53-69).
- MongoDB must be a replica set: booking creation and cancellation use multi-document transactions (BookingService.cs:71-81, 107-118).
- This repo only WRITES the outbox. The relay to the broker is not here; event-publisher relays it (event-publisher/src/EventPublisher.Infrastructure/MongoOutboxStore.cs:32).
- Routing key is the event type `booking.created` on exchange `ticketing.events` (src/BookingApi.Application/Contracts/BookingCreated.cs:24).
- Cancellation publishes NOTHING: no outbox message, so downstream services (e.g. notifications) never learn of a cancel (BookingService.cs:88; README.md:27).
- Cancel time rule: 409 when `event.startsAt <= now`, checked BEFORE any write, so a refused cancel changes and releases nothing (BookingService.cs:97-103).
- Cancel is idempotent-safe: `TryCancelAsync` is a conditional update (id + email + status confirmed), so a repeat or concurrent cancel cannot release seats twice; a mismatched email looks like 404, not 403 (src/BookingApi.Infrastructure/Repositories.cs:78-98).
- Cancelled bookings stay in `bookings` (status `cancelled`, `cancelledAt` set) and still appear in `GET /bookings` (README.md:28; Repositories.cs:64-68).
- `BookingDocument` has `[BsonIgnoreExtraElements]` and `cancelledAt` is `[BsonIgnoreIfNull]`, so old documents without it still deserialize and confirmed bookings carry no field (src/BookingApi.Infrastructure/Documents.cs:20,29). `EventDocument` has no such attribute.
- Partition = Murmur3-32 (seed 0) of the concert id mod `Outbox__PartitionCount` (64). Changing the count re-maps keys, so drain the outbox first. Never use `string.GetHashCode()` (README.md:67-70; src/BookingApi.Application/Partitioning/Partitioner.cs).
- Relay ordering index: `partition` asc, `priority` desc, `createdAt` asc; unique index on `eventId` (src/BookingApi.Infrastructure/DatabaseInitializer.cs:17-24).
- Payload JSON field names (camelCase) are the published contract. `bookedAt` format is `yyyy-MM-dd'T'HH:mm:ss.fff'Z'` (BookingService.cs:26).
- Validation: quantity 1-10, email trimmed and lowercased, must be a valid address containing a '.' (BookingService.cs:123-131). `GET /bookings` requires `email` or returns 400; cancel also requires `email` (400) (BookingService.cs:93).
- Seat reservation is a conditional `$inc` (`availableSeats >= qty`). No match gives 404 or 409 depending on a follow-up lookup (Repositories.cs:28-41). Release is an unconditional `$inc` (Repositories.cs:43-52); it does not cap at `capacity`.
- Startup retries DB init 10 times, 3s apart, before failing. This creates indexes and seeds 61 demo events if `events` is empty (Program.cs:28-44; DatabaseInitializer.cs).
- No auth on any route [TBD: confirm auth is handled at a gateway outside this repo].

## Exposes
- `GET /healthz` returns `{status:"ok"}` (src/BookingApi.Api/Program.cs:22)
- `GET /events`, `GET /events/{id}` (404 if unknown) (src/BookingApi.Api/Endpoints.cs:9-13)
- `POST /bookings` takes `{eventId,email,quantity}` and returns 201. Errors: 400, 404, 409 (Endpoints.cs:16-20)
- `POST /bookings/{id}/cancel` takes `{email}` and returns 200 with the cancelled booking (`status:"cancelled"`, `cancelledAt`). Errors: 400 missing email, 404 unknown booking/other email's booking/missing event, 409 already cancelled or event started (Endpoints.cs:22-24; src/BookingApi.Api/DomainExceptionHandler.cs:32-44)
- `GET /bookings?email=` returns bookings newest first, cancelled included (Endpoints.cs:26-27)
- Errors are RFC 7807 problem details (src/BookingApi.Api/DomainExceptionHandler.cs); `X-Request-Id` middleware (RequestIdMiddleware.cs).
- Event `booking.created`, routing key `booking.created`, payload `{bookingId,eventId,email,quantity,bookedAt}` (src/BookingApi.Application/Contracts/BookingCreated.cs). It is written to the `outbox` collection, not sent directly.

## Consumes
- MongoDB only (replica set), via `Mongo__ConnectionString` (src/BookingApi.Infrastructure/ServiceCollectionExtensions.cs).
- No calls to other services and no queue consumers found.

## Data
- Owns (writes) in database `ticketing`: `events` (seat counts, seeded; `availableSeats` decremented on book, incremented on cancel), `bookings` (index email, bookedAt desc; fields incl. `status`, optional `cancelledAt`), `outbox` (src/BookingApi.Infrastructure/Repositories.cs, Documents.cs:7-38).
- Reads: none outside these.

## Configuration
`PORT`, `DOTNET_ENVIRONMENT` (`dev`/`docker`; selects appsettings.<env>.json), `Mongo__ConnectionString`, `Mongo__Database`, `Outbox__PartitionCount` (README.md:72-83; src/BookingApi.Api/appsettings.json).

## Entry points
- src/BookingApi.Api/Program.cs
- src/BookingApi.Api/Endpoints.cs
- src/BookingApi.Application/Services/BookingService.cs
- src/BookingApi.Infrastructure/Repositories.cs
- src/BookingApi.Infrastructure/ServiceCollectionExtensions.cs
- src/BookingApi.Infrastructure/DatabaseInitializer.cs
