---
repo: points-worker
analyzed_commit: 05df33e600a09d2ac958dfbe454b3e4c388a19fd
analyzed_at: 2026-12-09
role: Queue worker that awards loyalty points (10 per seat) for booking.created events, once per booking
publishes:
consumes: booking.created
http:
calls:
owns_data: points
reads_data:
---
<!-- Front matter lists are comma separated and must match the sections below; query.py answers cross-repo questions from them. -->

# points-worker

**Role:** Consumes booking.created from RabbitMQ and writes one points document per booking to MongoDB.
**Stack:** Node.js (ESM, engines >=26, image node:26-alpine), amqplib 2.4.3, mongodb driver 7.9.1 (`package.json`, `Dockerfile`).

## Build, run, test
- `npm ci`, `npm start` (runs `node src/main.js`), `npm test` (`node --test`) (`package.json`).
- Single test file: `node --test test/points.test.js`.
- `.nvmrc` pins Node 26, matching `engines` (`.nvmrc`).
- Docker: `Dockerfile` installs prod deps only, runs as `node` user.

## Gotchas for agents
- Idempotency relies on `_id = bookingId` in `points`; duplicate key (11000) is treated as "already awarded" and acked (`src/store.js:11-18`).
- Invalid messages (bad JSON, missing bookingId/eventId/email/bookedAt, quantity not an integer >= 1) are nacked without requeue and go to the DLQ (`src/points.js:9-15`, `src/consumer.js:12-19,38`). Malformed JSON throws inside parse and is also rejected.
- Any other error (e.g. MongoDB down) nacks WITH requeue, so a persistent failure loops forever with no backoff (`src/consumer.js:39-42`).
- Email is trimmed and lowercased before storage (`src/points.js:4-6`).
- Points rule is a constant `POINTS_PER_SEAT = 10` (`src/points.js:2`); changing it does not recompute existing documents.
- The exchange `ticketing.events` belongs to the ticketing team; this worker only asserts it (topic, durable) (`src/consumer.js:4,28`). The payload contract (bookingId, eventId, email, quantity, bookedAt) is defined by the publisher outside this repo: `ticketing:booking-api` `src/BookingApi.Application/Contracts/BookingCreated.cs`, relayed by `ticketing:event-publisher`, and it matches what the worker validates (`src/points.js:9-15`; `hub/system/ecosystem.md:56`; `ticketing:booking-api` services/booking-api.md:41, `ticketing:event-publisher` services/event-publisher.md:39).
- No handling of cancellations or refunds; no points reversal exists in this repo.
- Connection loss is not handled: no reconnect or error listeners in `src/main.js`/`src/consumer.js`. The knowledge repo's `docker-compose.yml:13` sets `restart: unless-stopped`, so the container restarts if the process exits; a dropped connection that does not exit the process is not recovered.
- Default URIs fall back to local guest/localhost values when env vars are unset (`src/main.js:4-5`).

## Exposes
- No HTTP routes. No published events.

## Consumes
- RabbitMQ exchange `ticketing.events` (topic), routing key `booking.created`, queue `loyalty.booking-created`, prefetch 10 (`src/consumer.js:5-7,33-34`).
- Dead-letter: exchange `loyalty.dlx` (direct), queue `loyalty.booking-created.dlq` (`src/consumer.js:8-9,29-32`). Nothing in this repo consumes the DLQ.

## Data
- Writes MongoDB database `loyalty`, collection `points` (owner): fields `_id`(bookingId), email, eventId, points, awardedAt; index on `email` (`src/store.js`).
- Reads nothing else.

## Configuration
- `MONGO_URI`, `RABBITMQ_URI` (`src/main.js`).

## Entry points
- `src/main.js` (starts store and consumer)
- `src/consumer.js` (`consume`, `handle`)
- `src/points.js`, `src/store.js`
- `test/points.test.js`
