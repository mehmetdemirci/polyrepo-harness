# System overview

<!-- Written by /polyrepo:init from the service pages. Every claim cites repo/path. -->

## What the system does
Awards loyalty points for ticket bookings and lets clients read a customer's balance. The worker awards 10 points per seat for each `booking.created` event; the API returns the summed balance per email (points-worker/src/points.js, points-api/src/store.js).

## Diagram
```mermaid
flowchart LR
  ticketing[ticketing:booking-api outbox<br/>relayed by ticketing:event-publisher] -- booking.created --> X[(ticketing.events)]
  X --> Q[loyalty.booking-created]
  Q --> W[points-worker]
  Q -. invalid .-> DLQ[loyalty.booking-created.dlq]
  W -- insert --> M[(MongoDB loyalty.points)]
  M -- sum by email --> A[points-api]
  client --> A
```

## Main flows
- Award: ticketing:booking-api writes `booking.created` to its outbox and ticketing:event-publisher relays it to `ticketing.events` with payload bookingId, eventId, email, quantity, bookedAt (ticketing hub: services/booking-api.md:41, services/event-publisher.md:39) → worker validates, inserts one `points` doc with `_id` = bookingId (duplicate = already awarded, acked) (points-worker/src/consumer.js, src/store.js).
- Read: `GET /points/{email}` → `$group`/`$sum` over `points` for that email; unknown email gives 200 with 0 (points-api/src/http.js, src/store.js).

See [ecosystem.md](ecosystem.md) for edges and contracts.

## Domain language
| Term | Meaning | Name in each repo | Source |
|---|---|---|---|
| Booking | A ticket purchase that triggers points | worker: `bookingId` (becomes `_id` in `points`) | points-worker/src/store.js |
| Points | 10 per seat booked | worker: `points` field, `POINTS_PER_SEAT`; api: `points` in response | points-worker/src/points.js, points-api/src/http.js |
| Seats | Quantity booked | worker: `quantity` in event | points-worker/src/points.js |

Invariants:
- One award per booking: `_id` = bookingId, duplicates are acked without a second award (points-worker/src/store.js:13-16).
- Emails are stored and queried trimmed and lowercase (points-worker/src/points.js:5, points-api/src/points.js:2).
- points-api never writes (points-api/src/store.js).

## Repos by role
| Repo | Role | Stack |
|---|---|---|
| points-worker | Queue worker that awards points for `booking.created` | Node.js, amqplib, mongodb |
| points-api | Read-only HTTP API for a points balance | Node.js, node:http, mongodb |

## Known unknowns
- [TBD] Should the DLQ `loyalty.booking-created.dlq` be drained or alerted on? Nothing consumes it.
- [TBD] Should a persistent non-validation error stop requeueing forever (no backoff)? (points-worker/src/consumer.js:39-42)
- [TBD] Should cancellations or refunds reverse points? No handling exists.
- [TBD] Is points-api protected by auth at a gateway? None in the repo.
