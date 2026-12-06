# System overview

<!-- Written by /polyrepo:init from the service pages. Every claim cites repo/path. -->

## What the system does
A concert ticketing system. Users browse events, book seats and see their bookings and confirmation notifications. Bookings are stored synchronously; notifications are created asynchronously from a `booking.created` event (booking-api/README.md:3; notification-service/src/NotificationService.Application/BookingCreatedHandler.cs). Edges, contracts and change impact are in [ecosystem.md](ecosystem.md).

## Diagram
```mermaid
flowchart LR
  user([browser]) --> web[web: SPA + Express]
  web -->|/api/*| gw[api-gateway: KrakenD]
  gw --> booking[booking-api]
  gw --> notif_api[notification-service Api]
  booking -->|events, bookings, outbox| mongo[(MongoDB)]
  mongo -->|outbox| pub[event-publisher]
  pub -->|booking.created| mq{{RabbitMQ ticketing.events}}
  mq --> notif_w[notification-service Worker]
  notif_w --> mongo
  notif_api --> mongo
  e2e[e2e-tests] -.-> web
  e2e -.-> gw
```

## Main flows
1. **Browse events:** browser → web `/api/events` (proxied) → gateway → booking-api `GET /events` (web/server/src/app.ts:41; api-gateway/config/settings/shared/endpoints.json).
2. **Book seats:** browser → web → gateway (rate limited) → booking-api `POST /bookings`. One transaction reserves seats, inserts the booking and inserts an `outbox` document (booking-api/src/BookingApi.Application/Services/BookingService.cs:69-79).
3. **Notify:** event-publisher polls its partition slice of `outbox`, publishes `booking.created` with confirms, deletes the document. notification-service Worker consumes it and stores one notification, de-duplicated on `message-id` (event-publisher OutboxRelay.cs:9-15; notification-service MongoNotificationRepository.cs:29).
4. **My overview:** browser → web `GET /api/me/overview?email=` → gateway for bookings and notifications in parallel. One failure gives 200 with `degraded: true`; both failing gives 502 (web/server/src/application/overview.ts:29).

## Domain language
| Term | Meaning | Source |
|---|---|---|
| Event / concert | A show with seat capacity (`events` collection). Its id is the partition key | booking-api/src/BookingApi.Infrastructure/Repositories.cs |
| Booking | A reservation of 1..10 seats for an email | booking-api BookingService.cs:84-92 |
| Outbox | Collection of integration messages written with the booking, deleted once published | booking-api/README.md:51-53; event-publisher MongoOutboxStore.cs:14 |
| Outbox `eventId` | The message id (= AMQP `message-id`), not the concert id | booking-api BookingService.cs:60-67 |
| `payload.eventId` | The concert id | notification-service Contracts/BookingCreated.cs:11 |
| Partition | Murmur3-32 of the concert id mod 64; replica i relays `partition % ReplicaCount == i` | booking-api Partitioner.cs; event-publisher ReplicaAssignment.cs |
| Degraded overview | Overview with one upstream failing | web overview.ts:29 |

Invariants:
- Seats are never oversold: reservation is a conditional `$inc` on `availableSeats >= qty` (booking-api/src/BookingApi.Infrastructure/Repositories.cs:28-41).
- A booking and its outbox message are written in one transaction, so MongoDB must be a replica set (booking-api BookingService.cs:69-79).
- Events for one concert are relayed in order: one replica owns each partition, and a batch stops at the first failed publish (event-publisher OutboxRelay.cs:39-44).
- A message is processed at most once per `message-id` by notification-service (unique index on `eventId`).
- Emails are trimmed and lowercased on booking and on notification lookup (booking-api BookingService.cs:94; web overview.ts:23).

## Repos by role
| Repo | Role | Stack |
|---|---|---|
| web | SPA, overview aggregation, proxy to gateway | TypeScript, React 19, Express 5 |
| api-gateway | Public edge: routes, CORS, rate limit | KrakenD 3.0 |
| booking-api | Events, bookings, outbox writer | .NET 10, MongoDB |
| event-publisher | Outbox → RabbitMQ relay | .NET 10, MongoDB, RabbitMQ |
| notification-service | Consumer worker + read API | .NET 10, RabbitMQ, MongoDB |
| e2e-tests | Black-box tests of the running stack | Playwright |

Not a repo: `docker-compose.yml` at the workspace root wires the stack (MongoDB, RabbitMQ, two event-publisher replicas).

## Known unknowns
- [TBD] Should the gateway or any service authenticate callers? Nothing in booking-api or the gateway does (booking-api/src/BookingApi.Api/Endpoints.cs; api-gateway CORS allows any origin).
- [TBD] Where does CI live? None of booking-api, notification-service or e2e-tests contains a pipeline.
- [TBD] Which event types besides `booking.created` will booking-api write? The relay copies `type` blindly.
- [TBD] How should a poison outbox document be handled? It blocks its replica slice (event-publisher OutboxRelay.cs:39-44), and a throwing message loops forever in notification-service (RabbitMqConsumer.cs:65-70).
- [TBD] `docker-compose.yml` sits outside every repo; which team owns it?
- api-gateway's test (`sh check.sh`) needs Docker, and e2e-tests needs the full stack; `/polyrepo:verify` uses `npm run typecheck` for e2e-tests.
