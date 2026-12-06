# System overview

<!-- Written by /polyrepo:init from the service pages. Every claim cites repo/path. -->

## What the system does
A concert ticketing demo: users browse events, book seats and get a booking confirmation notification. Bookings reserve seats atomically in booking-api (`booking-api/src/BookingApi.Application/Services/BookingService.cs:69`). Notifications are created asynchronously via an outbox, RabbitMQ and notification-service. Details of each edge: [ecosystem.md](ecosystem.md).

## Diagram
```mermaid
flowchart LR
  browser --> web
  web -->|/api/* proxy, overview| gw[api-gateway]
  tests[functional, e2e, load tests] --> gw
  gw --> booking[booking-api]
  gw --> notifapi[notification-service api]
  booking -->|insert outbox| mongo[(MongoDB)]
  mongo -->|read, delete outbox| pub[event-publisher]
  pub -->|booking.created| mq{{RabbitMQ ticketing.events}}
  mq --> worker[notification-service worker]
  worker --> mongo
  notifapi --> mongo
```

## Main flows
- **Browse**: browser, web server proxy, gateway `GET /api/events`, booking-api `GET /events` (`api-gateway/config/settings/shared/endpoints.json`).
- **Book**: `POST /api/bookings` (rate limited per IP at the gateway), booking-api reserves seats and writes `booking.created` to the outbox in one Mongo transaction.
- **Notify**: event-publisher (2 static replicas, partition `% 2`) publishes to `ticketing.events`; notification-service worker stores one notification per message-id.
- **My bookings**: web `GET /api/me/overview` calls gateway bookings and notifications in parallel; degrades to partial results (`web/server/src/application/overview.ts:29`).

## Domain language
| Term | Meaning | Name in each repo | Source |
|---|---|---|---|
| Concert / event | A show with seat capacity | booking-api `events` collection, `eventId`; payload `eventId` | booking-api/.../DatabaseInitializer.cs |
| Outbox event id | Unique id of one integration message | outbox `eventId` = AMQP message-id; notification-service stores it as `eventId` (not the concert id) | notification-service/.../BookingCreatedHandler.cs:47 |
| Partition | Ordering slice of the outbox | `partition` (booking-api, event-publisher), `PARTITION_COUNT` (functional-tests) | booking-api/.../Partitioner.cs |
| Seats | Free capacity | `availableSeats`, `capacity` | booking-api/.../Repositories.cs:28-40 |

Invariants:
- A seat is never sold twice: reservation is a conditional `$inc` on `availableSeats` inside a transaction (booking-api/src/BookingApi.Infrastructure/Repositories.cs:28-40).
- Quantity per booking is 1..10 (booking-api/.../BookingService.cs:23).
- Same concert id always maps to the same outbox partition and replica, so per-concert order holds (booking-api Partitioner, event-publisher MongoOutboxStore.cs:18-19).
- Emails are lowercased before use in booking-api and web (`BookingService.cs`, `web/server/src/application/overview.ts:23`).

## Repos by role
| Repo | Role | Stack |
|---|---|---|
| api-gateway | Public edge: routes, rate limit, CORS | KrakenD 3.0 |
| booking-api | Events, bookings, outbox writer | .NET 10, MongoDB |
| event-publisher | Outbox to RabbitMQ relay | .NET 10 worker |
| notification-service | Consumes events, serves notifications (api + worker) | .NET 10, MongoDB, RabbitMQ |
| web | SPA, overview aggregation, proxy | React 19, Express 5 |
| functional-tests | Rule-level tests via gateway | Node test runner |
| e2e-tests | Browser and API journeys | Playwright |
| load-tests | Read and booking load | k6 |

## Known unknowns
- [TBD] Should a poison outbox document be skipped or dead-lettered? Today it blocks its replica's slice (event-publisher/.../OutboxRelay.cs:39-44).
- [TBD] Is any real email/SMS sent? notification-service only persists a record.
- [TBD] Does notification-service lowercase the email on write? The worker stores it unnormalized while the API matches lowercased (notification-service/.../BookingCreatedHandler.cs:48).
- [TBD] Is a trusted-proxy or client-IP header configured for the gateway's per-IP rate limit behind `web`'s proxy?
- [TBD] Is there CI for any repo? None found for e2e-tests and load-tests; functional-tests, e2e-tests and load-tests need the compose stack, so they have no `--test` command.
