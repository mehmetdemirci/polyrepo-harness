# System overview

<!-- Written by /polyrepo:init from the service pages. Every claim cites repo/path. -->

## What the system does
A concert ticketing demo: users browse concerts, book seats and get a stored booking confirmation. booking-api reserves seats and writes `booking.created` to an outbox in one Mongo transaction (`booking-api/src/BookingApi.Application/Services/BookingService.cs:69`); event-publisher relays the outbox to RabbitMQ, where notification-service and the loyalty team's points-worker consume it. Every edge, contract and impact: [ecosystem.md](ecosystem.md), whose generated graph shows the whole system. The stack runs from `polyrepo/docker-compose.yml`.

## Main flows

### Browse
Gateway `GET /api/events` and `/api/events/{id}` map to booking-api (`api-gateway/config/settings/shared/endpoints.json`, `booking-api/src/BookingApi.Api/Endpoints.cs:9-23`); web proxies every `/api/*` it doesn't handle itself (`web/server/src/app.ts:41`).
```mermaid
flowchart LR
  B[browser SPA] -->|GET /api/events| W[web server]
  W -->|proxy| G[api-gateway]
  G -->|GET /events| BA[booking-api]
  BA --> DB[(ticketing.events)]
```

### Book
`POST /api/bookings` is the only rate-limited route, 10 req/s per client IP (`api-gateway/config/settings/shared/ratelimits.json:2`). booking-api validates quantity 1..10 and the email, reserves seats with a conditional `$inc`, and writes the booking and the outbox document in one transaction (`booking-api/src/BookingApi.Application/Services/BookingService.cs:23,69`, `booking-api/src/BookingApi.Infrastructure/Repositories.cs:28-40,61`).
```mermaid
flowchart LR
  B[browser SPA] -->|POST /api/bookings| W[web server]
  W -->|proxy| G[api-gateway]
  G -->|rate limit, then POST /bookings| BA[booking-api]
  BA -->|$inc availableSeats| E[(events)]
  BA -->|insert| BK[(bookings)]
  BA -->|insert booking.created| O[(outbox)]
  G -.->|429| W
  BA -.->|409 not enough seats| G
```

### Notify (asynchronous)
event-publisher replica `i` of 2 relays outbox partitions where `partition % 2 == i`, publishes with message-id = outbox `eventId`, then deletes the document (`event-publisher/src/EventPublisher.Infrastructure/MongoOutboxStore.cs:18-19`, `event-publisher/src/EventPublisher.Application/OutboxMessageMapper.cs:32`, `polyrepo/docker-compose.yml:65-75`). Each consumer has its own queue and DLQ (`notification-service/src/NotificationService.Infrastructure/Options.cs:18-26`; loyalty hub `services/points-worker.md:40-41`).
```mermaid
flowchart LR
  O[(ticketing.outbox)] -->|partition % 2 == 0| P0[event-publisher-0]
  O -->|partition % 2 == 1| P1[event-publisher-1]
  P0 --> X{{ticketing.events}}
  P1 --> X
  X -->|booking.created| Q1[notifications.booking-created]
  X -->|booking.created| Q2[loyalty.booking-created]
  Q1 --> NW[notification-worker]
  NW --> N[(notifications)]
  Q2 --> LW[loyalty:points-worker]
  LW --> PT[(loyalty points)]
  Q1 -.->|invalid| D1[notifications DLQ]
  Q2 -.->|invalid| D2[loyalty DLQ]
```

### My bookings
web's own `GET /api/me/overview` calls the gateway's bookings and notifications lists in parallel and returns 200 with `degraded: true` when one fails, 502 when both do (`web/server/src/infrastructure/gatewayClient.ts:11-17`, `web/server/src/application/overview.ts:29-50`).
```mermaid
flowchart LR
  B[browser SPA] -->|GET /api/me/overview| W[web server]
  W -->|GET /api/bookings?email=| G[api-gateway]
  W -->|GET /api/notifications?email=| G
  G -->|GET /bookings| BA[booking-api]
  G -->|GET /notifications| NA[notification-api]
  BA --> BK[(bookings)]
  NA --> N[(notifications)]
```

## Domain language
| Term | Meaning | Name in each repo | Source |
|---|---|---|---|
| Concert | A show with seat capacity | booking-api `events` collection, `id`; payload and API field `eventId` | booking-api/src/BookingApi.Infrastructure/DatabaseInitializer.cs:12-24 |
| Booking | Seats reserved for one email | booking-api `bookings`; `bookingId` in the payload; loyalty:points-worker `_id` of a points document | booking-api/src/BookingApi.Application/Contracts/BookingCreated.cs; loyalty hub services/points-worker.md:26 |
| Message id | Unique id of one integration message, the dedupe key | outbox `eventId` = AMQP message-id; notification-service stores it as `eventId` (not the concert id) | event-publisher/src/EventPublisher.Application/OutboxMessageMapper.cs:32; notification-service/src/NotificationService.Application/BookingCreatedHandler.cs:47-48 |
| Partition | Ordering slice of the outbox | `partition` (booking-api, event-publisher), `PARTITION_COUNT` (functional-tests) | booking-api/src/BookingApi.Application/Partitioning/Partitioner.cs:12; functional-tests/lib/partition.js:1-5 |
| Replica | One event-publisher instance, owning `partition % n == i` | `REPLICA_INDEX`, `Outbox:ReplicaCount`; compose services `event-publisher-0/1` | event-publisher/src/EventPublisher.Worker/Program.cs:18-30; polyrepo/docker-compose.yml:65,71 |
| Seats | Free capacity of a concert | `availableSeats`, `capacity` | booking-api/src/BookingApi.Infrastructure/Repositories.cs:28-40 |
| Notification | Stored confirmation text for a booking; nothing is sent | notification-service `notifications` | notification-service/src/NotificationService.Domain/Notification.cs:15 |
| Points | Loyalty award, 10 per seat (another team) | loyalty:points-worker `points` | loyalty hub services/points-worker.md:30,44 |

Invariants:
- A seat is never sold twice: the reservation is a conditional `$inc` on `availableSeats` inside a transaction (`booking-api/src/BookingApi.Infrastructure/Repositories.cs:28-40`).
- Quantity per booking is 1..10, enforced by booking-api and mirrored by web's config (`booking-api/src/BookingApi.Application/Services/BookingService.cs:23`, `web/server/config/config.docker.json:9`).
- One concert id always maps to the same outbox partition and replica, so order holds per concert (`booking-api/src/BookingApi.Application/Partitioning/Partitioner.cs:12`, `event-publisher/src/EventPublisher.Infrastructure/MongoOutboxStore.cs:18-19`).
- Emails are trimmed and lowercased by booking-api before storing and by web and notification-service before lookup (`booking-api/src/BookingApi.Application/Services/BookingService.cs:94`, `web/server/src/application/overview.ts:23`, `notification-service/src/NotificationService.Api/Program.cs:19`).
- At most one notification per message id and one points document per booking (`notification-service/src/NotificationService.Infrastructure/MongoNotificationRepository.cs:29`; loyalty hub services/points-worker.md:26).

## Repos by role
| Repo | Role | Stack |
|---|---|---|
| api-gateway | Public edge: routes, rate limit, CORS | KrakenD 3.0 |
| booking-api | Concerts, bookings, outbox writer | .NET 10, MongoDB |
| event-publisher | Outbox to RabbitMQ relay, 2 replicas | .NET 10 worker |
| notification-service | Consumes `booking.created`, serves notifications (api + worker images) | .NET 10, MongoDB, RabbitMQ |
| web | SPA, overview aggregation, proxy | React 19, Express 5 |
| functional-tests | Rule-level tests via the gateway | Node test runner |
| e2e-tests | Browser and API journeys | Playwright |
| load-tests | Read and booking load | k6 |

## Known unknowns
- [TBD] Should a poison outbox document be skipped or dead-lettered? Today it blocks its replica's slice (`event-publisher/src/EventPublisher.Application/OutboxRelay.cs:39-44`).
- [TBD] Should notification-service send a real email or SMS? It only stores a record (`notification-service/src/NotificationService.Domain/Notification.cs:15`).
- [TBD] Should the gateway's per-IP rate limit use the client address that web appends to `x-forwarded-for`? Behind web's proxy, browsers may all share web's IP (`api-gateway/config/settings/shared/ratelimits.json:2`, `web/server/src/infrastructure/gatewayProxy.ts:26-29`).
- [TBD] Who approves a change to the `booking.created` payload with the loyalty team? The payload carries no version, and loyalty:points-worker dead-letters messages missing a field (loyalty hub services/points-worker.md:27).
- [TBD] Where should e2e-tests, functional-tests and load-tests run in CI? None has a CI file, and all need the compose stack, so none has a `--test` command (`hub/polyrepo.json`).
