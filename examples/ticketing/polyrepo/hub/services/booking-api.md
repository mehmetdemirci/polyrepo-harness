---
repo: booking-api
analyzed_commit: 47dee0278d5ae9b1d4fa7e51b0b80bbd159429bc
analyzed_at: 2026-12-05
role: HTTP API for events and bookings; writes booking.created integration events to a MongoDB outbox
publishes: booking.created
consumes:
http: GET /healthz, GET /events, GET /events/{id}, POST /bookings, GET /bookings
calls:
owns_data: events, bookings, outbox
reads_data:
---
<!-- Front matter lists are comma separated and must match the sections below; query.py answers cross-repo questions from them. -->

# booking-api

**Role:** Owns concerts (events with seat capacity) and bookings; each booking atomically reserves seats and writes a `booking.created` outbox document.
**Stack:** C# / .NET 10, ASP.NET Core minimal API, MongoDB.Driver, xUnit (`README.md`, `Dockerfile:1`).

## Build, run, test
- Test all: `dotnet test` (fakes, no DB needed: `tests/BookingApi.Tests/Fakes.cs`).
- Single test: `dotnet test --filter "FullyQualifiedName~PartitioningTests"` (standard xUnit filter; class in `tests/BookingApi.Tests/PartitioningTests.cs`).
- Run: `dotnet run --project src/BookingApi.Api` (needs a MongoDB replica set; env `dev` set by `src/BookingApi.Api/Properties/launchSettings.json`).
- Docker: `Dockerfile` runs tests during the build, then publishes; listens on 8001.

## Gotchas for agents
- Nothing in this repo relays the outbox to a broker; it only writes documents (`src/BookingApi.Infrastructure/Repositories.cs:61`). Relay service: event-publisher reads and deletes `outbox` (`event-publisher/src/EventPublisher.Infrastructure/MongoOutboxStore.cs`).
- Mongo must be a replica set: `POST /bookings` uses a multi-document transaction (`src/BookingApi.Application/Services/BookingService.cs:69`, `src/BookingApi.Infrastructure/MongoTransactions.cs`).
- Outbox `eventId` is the message id (unique index); `payload.eventId` is the concert id (`README.md`, `src/BookingApi.Infrastructure/DatabaseInitializer.cs:22`).
- Partition = Murmur3-32(concert id) % `Outbox:PartitionCount` (64). Changing the count re-maps keys; drain the outbox first. Never use `string.GetHashCode()` (`src/BookingApi.Application/Partitioning/Partitioner.cs`, `README.md`).
- Seat reservation is a conditional `$inc` on `availableSeats`; 404 vs 409 is decided by a follow-up read (`src/BookingApi.Infrastructure/Repositories.cs:28-40`).
- Validation: quantity 1-10, email trimmed and lowercased, must contain a dot (`BookingService.cs:23,84-94`). `GET /bookings` requires `email`, otherwise 400.
- Errors are problem+json: 400, 404, 409 (`src/BookingApi.Api/DomainExceptionHandler.cs`).
- Startup retries index creation and seeding up to 10 times, 3 s apart; the process then crashes (`src/BookingApi.Api/Program.cs:28-44`). Seeds demo events only if `events` is empty (`DatabaseInitializer.cs:27`).
- `bookedAt` is formatted `yyyy-MM-dd'T'HH:mm:ss.fff'Z'` (`BookingService.cs:24`).

## Exposes
- `GET /healthz` (`src/BookingApi.Api/Program.cs:22`)
- `GET /events`, `GET /events/{id}`, `POST /bookings` (201; body `{eventId,email,quantity}`), `GET /bookings?email=` (`src/BookingApi.Api/Endpoints.cs:9-23`)
- Event `booking.created`, written to the `outbox` collection, not published directly. Payload: bookingId, eventId, email, quantity, bookedAt (`src/BookingApi.Application/Contracts/BookingCreated.cs`). Outbox priority comes from `OutboxPriorities` (`src/BookingApi.Application/Outbox/OutboxMessage.cs:26`).

## Consumes
- MongoDB (replica set) only. No calls to other services and no consumed events found.

## Data
- Owns `events` (seeded from `src/BookingApi.Infrastructure/Seed/events.json`), `bookings` (index email, bookedAt desc) and `outbox` (indexes partition/priority desc/createdAt, and unique eventId) in database `ticketing` (`DatabaseInitializer.cs`).
- Reads no collections it does not own.

## Configuration
`PORT`, `DOTNET_ENVIRONMENT` (`dev` or `docker`; files `src/BookingApi.Api/appsettings.*.json`), `Mongo__ConnectionString` (`<secret>`), `Mongo__Database`, `Outbox__PartitionCount`.

## Entry points
- `src/BookingApi.Api/Program.cs`
- `src/BookingApi.Api/Endpoints.cs`
- `src/BookingApi.Application/Services/BookingService.cs`
- `src/BookingApi.Infrastructure/ServiceCollectionExtensions.cs`
