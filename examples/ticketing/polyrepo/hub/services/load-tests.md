---
repo: load-tests
analyzed_commit: a719157d3ee19176c77f12bd9800f12c076f0af9
analyzed_at: 2026-12-05
role: k6 load scenarios (read and booking) run against the api-gateway
publishes:
consumes:
http:
calls: api-gateway
owns_data:
reads_data:
---
<!-- Front matter lists are comma separated and must match the sections below; query.py answers cross-repo questions from them. -->

# load-tests

**Role:** k6 load scenarios that hit the ticketing system through the KrakenD gateway and fail on missed thresholds.
**Stack:** k6 JavaScript scripts, run from the `grafana/k6:2.4.0` image (README.md:3). No package manifest or CI file in the repo.

## Build, run, test
Start the stack first (`docker compose up -d --build --wait` in `../polyrepo`, README.md:20).
- Read: `docker run --rm -i --network host grafana/k6:2.4.0 run - < scenarios/read.js`
- Booking: `docker run --rm -i --network host grafana/k6:2.4.0 run - < scenarios/booking.js`
- Without host networking: `docker run --rm -i --network ticketing-demo_default -e BASE_URL=http://api-gateway:8000 grafana/k6:2.4.0 run - < scenarios/read.js` (README.md:31)
- Validate a script without running: `docker run --rm -i grafana/k6:2.4.0 inspect - < scenarios/read.js`
- A missed threshold exits with code 99 (README.md:5). Each scenario is a separate file, so "single test" = run one script.

## Gotchas for agents
- Booking scenario consumes real seats (max 150 per run, `scenarios/booking.js:12`). It only books events with 1000+ free seats (`scenarios/booking.js:14`) so the e2e-tests and functional-tests seed data stays intact. It aborts if none qualify; reset with `docker compose down -v`.
- The gateway limits `POST /api/bookings` to 10/s per client IP (`scenarios/booking.js:2`). Booking runs at 5/s; 429 is an expected status, counted in `booking_rate_limited` (< 5%), not a failure (`scenarios/booking.js:62`). The limit itself is configured outside this repo [TBD: gateway config file in api-gateway].
- `read.js` setup books one seat on the roomiest event and retries up to 20 times on 429 (`scenarios/read.js:41`). Its bookings check expects exactly 1 booking for the fresh email (`scenarios/read.js:64`).
- Notifications are created asynchronously, so the check only asserts 200 and an array, not content (`scenarios/read.js:66`).
- Thresholds are deliberately loose for slow CI runners (README.md:12). Re-running booking depletes the 2400-seat events over time.
- Tests assume response fields `id`, `availableSeats`, `status`, `eventId` (`scenarios/booking.js:69`); a gateway contract change breaks the checks.

## Exposes
Nothing. Scripts only; no routes or events.

## Consumes
Gateway routes called, via `BASE_URL` (default `http://localhost:8000`):
- `GET /api/events`, `GET /api/events/{id}`, `GET /api/bookings?email=`, `GET /api/notifications?email=` (`scenarios/read.js:9`)
- `POST /api/bookings` body `{eventId, email, quantity}`, expects 201 (`scenarios/booking.js:59`)

## Data
Owns none. Indirectly creates bookings with emails `load-reader-<ts>@example.com` and `load-booker-<runId>-<n>@example.com` in the system under test.

## Configuration
- `BASE_URL` env var (`scenarios/read.js:8`, `scenarios/booking.js:10`).

## Entry points
- `scenarios/read.js`
- `scenarios/booking.js`
