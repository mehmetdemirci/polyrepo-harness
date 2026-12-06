---
repo: booking-api
analyzed_commit: 58f7e4fdb1a18351e3ff13e92048e4b6309555a9
analyzed_at: 2026-12-04
role: HTTP API owning events and bookings; writes booking.created integration events to a MongoDB outbox in the same transaction
publishes: booking.created
consumes:
http: GET /healthz, GET /events, GET /events/{id}, POST /bookings, GET /bookings
calls:
owns_data: events, bookings, outbox
reads_data:
---
<!-- Front matter lists are comma separated and must match the sections below; query.py answers cross-repo questions from them. -->

# booking-api

**Role:** Owns concerts (events with seat capacity) and bookings; each booking atomically reserves seats, stores the booking and writes a `booking.created` outbox document.
**Stack:** C# / .NET 10, ASP.NET Core minimal API, MongoDB.Driver, xUnit (README.md:3; src/BookingApi.Api/BookingApi.Api.csproj).

## Build, run, test
- Test (no DB needed, fakes): `dotnet test` (README.md:88)
- Single test: `dotnet test --filter "FullyQualifiedName~BookingServiceTests"` (standard xUnit filter; tests in tests/BookingApi.Tests/)
- Run: `dotnet run --project src/BookingApi.Api` (needs a MongoDB replica set; README.md:89)
- Docker: `Dockerfile` at repo root; env `docker` is set by compose outside this repo [TBD: compose file location].
- Default port 8001 (src/BookingApi.Api/Program.cs:7).

## Gotchas for agents
- Outbox `eventId` is the MESSAGE id; `payload.eventId` is the CONCERT id (README.md:51-53; src/BookingApi.Application/Services/BookingService.cs:60-67).
- MongoDB must be a replica set: booking creation uses a multi-document transaction (BookingService.cs:69-79).
- This repo only WRITES the outbox. The relay to the broker is not here event-publisher relays it (event-publisher/src/EventPublisher.Infrastructure/MongoOutboxStore.cs:32)..
- Routing key is the event type `booking.created` on exchange `ticketing.events` (src/BookingApi.Application/Contracts/BookingCreated.cs:24).
- Partition = Murmur3-32 (seed 0) of the concert id mod `Outbox__PartitionCount` (64). Changing the count re-maps keys, so drain the outbox first. Never use `string.GetHashCode()` (README.md:67-70; src/BookingApi.Application/Partitioning/Partitioner.cs).
- Relay ordering index: `partition` asc, `priority` desc, `createdAt` asc; unique index on `eventId` (src/BookingApi.Infrastructure/DatabaseInitializer.cs:17-24).
- Payload JSON field names (camelCase) are the published contract. `bookedAt` format is `yyyy-MM-dd'T'HH:mm:ss.fff'Z'` (BookingService.cs:24).
- Validation: quantity 1-10, email trimmed and lowercased, must be a valid address containing a '.' (BookingService.cs:84-92). `GET /bookings` requires `email` or returns 400.
- Seat reservation is a conditional `$inc` (`availableSeats >= qty`). No match gives 404 or 409 depending on a follow-up lookup (src/BookingApi.Infrastructure/Repositories.cs:28-41).
- Startup retries DB init 10 times, 3s apart, before failing. This creates indexes and seeds 61 demo events if `events` is empty (Program.cs:28-44; DatabaseInitializer.cs).
- No auth on any route [TBD: confirm auth is handled at a gateway outside this repo].

## Exposes
- `GET /healthz` returns `{status:"ok"}` (src/BookingApi.Api/Program.cs:22)
- `GET /events`, `GET /events/{id}` (404 if unknown) (src/BookingApi.Api/Endpoints.cs:9-13)
- `POST /bookings` takes `{eventId,email,quantity}` and returns 201. Errors: 400, 404, 409 (Endpoints.cs:16-20)
- `GET /bookings?email=` returns bookings newest first (Endpoints.cs:22)
- Errors are RFC 7807 problem details (src/BookingApi.Api/DomainExceptionHandler.cs); `X-Request-Id` middleware (RequestIdMiddleware.cs).
- Event `booking.created`, routing key `booking.created`, payload `{bookingId,eventId,email,quantity,bookedAt}` (src/BookingApi.Application/Contracts/BookingCreated.cs). It is written to the `outbox` collection, not sent directly.

## Consumes
- MongoDB only (replica set), via `Mongo__ConnectionString` (src/BookingApi.Infrastructure/ServiceCollectionExtensions.cs).
- No calls to other services and no queue consumers found.

## Data
- Owns (writes) in database `ticketing`: `events` (seat counts, seeded), `bookings` (index email, bookedAt desc), `outbox` (src/BookingApi.Infrastructure/Repositories.cs, Documents.cs).
- Reads: none outside these.

## Configuration
`PORT`, `DOTNET_ENVIRONMENT` (`dev`/`docker`; selects appsettings.<env>.json), `Mongo__ConnectionString`, `Mongo__Database`, `Outbox__PartitionCount` (README.md:72-83; src/BookingApi.Api/appsettings.json).

## Entry points
- src/BookingApi.Api/Program.cs
- src/BookingApi.Api/Endpoints.cs
- src/BookingApi.Application/Services/BookingService.cs
- src/BookingApi.Infrastructure/ServiceCollectionExtensions.cs
- src/BookingApi.Infrastructure/DatabaseInitializer.cs
