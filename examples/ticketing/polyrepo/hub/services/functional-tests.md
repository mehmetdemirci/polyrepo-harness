---
repo: functional-tests
analyzed_commit: b7a2c6f828bf793eed648addd1d2ec2c7705bfaf
analyzed_at: 2026-12-09
role: Black-box functional tests of ticketing rules, run through the KrakenD api-gateway; publishes and owns nothing
publishes:
consumes:
http:
calls: api-gateway
owns_data:
reads_data:
---
<!-- Front matter lists are comma separated and must match the sections below; query.py answers cross-repo questions from them. -->

# functional-tests

**Role:** Test suite that checks one feature's rules at a time (events, bookings, notifications, gateway behaviour) over HTTP via the gateway (`README.md:3`).
**Stack:** Node >=26, built-in `node:test` and `fetch`, ES modules, no dependencies (`package.json:7-12`).

## Build, run, test
- Stack must already be up: `docker compose up -d --build --wait` in `../polyrepo` (`README.md:33`).
- All tests: `npm test` = `node --test --test-concurrency=1 --test-timeout=60000` (`package.json:8`).
- One file: `node --test test/bookings.test.js`. One test: `node --test --test-name-pattern="oversell" test/bookings.test.js`.
- No install step, no build, no lint config found.

## Gotchas for agents
- Gateway rate limit is 10 `POST /api/bookings`/s per client IP (burst 10); `postBooking` retries on 429 up to 40 times, 250 ms apart (`lib/gateway.js:6-7,41-52`). Files must run serially (`--test-concurrency=1`).
- The oversell test consumes seats: it sells out the event with the fewest seats left among those with 1-6 left, and is skipped once none qualifies until `docker compose down -v` (`test/bookings.test.js:8-16`). It books seats+4 (at most 10) in one burst.
- Other bookings take seats from the event with the most free seats (`lib/gateway.js:32`). e2e-tests (sibling suite) relies on events with 10+ free and fewer than 10 free seats (`README.md:19-22`).
- Emails are unique per run (`uniqueEmail`, `lib/gateway.js:27`), so reruns on the same data work.
- `lib/partition.js` duplicates booking-api's partitioning: Murmur3_x86_32 of concert id, `% 64`, then `% 2` replicas. `PARTITION_COUNT=64` (booking-api `Outbox:PartitionCount`) and `REPLICA_COUNT=2` (event-publisher `Outbox:ReplicaCount` in docker compose) are hard-coded (`lib/partition.js:1-5`). If either changes, the notification test breaks. Only the hash is checked here, against reference vectors (`test/notifications.test.js:8-13`), not the two counts.
- Notification `eventId` is the message id (UUID, idempotency key), not the concert id (`test/notifications.test.js:45-46`).
- Notification test waits up to 20 s for async delivery, then 2 s more to catch duplicates (`test/notifications.test.js:27-37`).
- Gateway test assertions pin exact CORS values, `Allow` headers and the 12 h max-age (`test/gateway.test.js:15-44`); they track gateway config in another repo. `evt-harbor-lights` is a hard-coded seed event id (`test/gateway.test.js:18`).
- Problem-details titles asserted: "Event not found", "Not enough seats", "Validation failed", "email query parameter is required" (`lib/gateway.js:63-71`, `test/notifications.test.js:62`).

## Exposes
Nothing. Rules covered, by file:
- `test/events.test.js`: ordering by `startsAt`, `0 <= availableSeats <= capacity`, 404 problem (`README.md:10`).
- `test/bookings.test.js`: no oversell, per-customer list newest first, email normalisation, quantity 1-10, 400/404/415 handling.
- `test/notifications.test.js`: one notification per booking across both publisher replicas, lookup by email.
- `test/gateway.test.js`: 404/405, CORS, `X-Request-Id`, rate limit scope, `/__health`.

## Consumes
Gateway routes, all defined in `api-gateway/config/settings/shared/endpoints.json` (`/__health` is KrakenD's built-in):
- GET `/api/events`, GET `/api/events/{id}`
- GET and POST `/api/bookings`
- GET `/api/notifications?email=`
- GET `/__health` (`test/gateway.test.js:85`)

Helpers are in `lib/gateway.js:22-25`. Directly calling any backend or the database is deliberately avoided (`lib/gateway.js:1`).

## Data
None owned or read directly; there is no database access. Tests create bookings (and so notifications) as a side effect, in data owned by booking-api (`bookings`) and notification-service (`notifications`, `notification-service/src/NotificationService.Infrastructure/MongoNotificationRepository.cs:21`).

## Configuration
- `API_URL` (default is the local gateway on port 8000) (`lib/gateway.js:4`).

## Entry points
- `package.json` (`scripts.test`)
- `test/*.test.js`
- `lib/gateway.js`, `lib/partition.js`
