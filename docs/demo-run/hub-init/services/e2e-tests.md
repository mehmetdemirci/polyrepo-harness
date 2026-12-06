---
repo: e2e-tests
analyzed_commit: 4176f272aea74414a9965251dc4ecc4dee9bdad5
analyzed_at: 2026-12-04
role: Playwright end-to-end test suite run from the host against the running ticketing stack; exposes nothing
publishes:
consumes:
http:
calls: api-gateway, web
owns_data:
reads_data:
---
<!-- Front matter lists are comma separated and must match the sections below; query.py answers cross-repo questions from them. -->

# e2e-tests

**Role:** Black-box tests of the ticketing system through the KrakenD gateway and the web server/SPA; no production code.
**Stack:** TypeScript, @playwright/test 1.65.2, typescript 7.0.2, Chromium only (`package.json:12-16`, `playwright.config.ts:23`).

## Build, run, test
- Needs a running stack first: `docker compose up -d --build` in the parent folder (`README.md:4`).
- `npm install && npx playwright install chromium`
- All: `npx playwright test` (or `npm test`); report: `npm run report`
- API specs only: `npm run test:api` (api + rate-limit); UI only: `npm run test:ui` (`package.json:6-10`)
- Single spec/test: `npx playwright test tests/api.spec.ts -g "409"`
- Typecheck: `npm run typecheck`

## Gotchas for agents
- Serial on purpose (`workers: 1`, `fullyParallel: false`): the rate-limit burst would starve other POST /api/bookings tests (`playwright.config.ts:12-14`).
- `rate-limit.spec.ts` sends 30 parallel POSTs with quantity 0 (no seats consumed); expects only 400/429, at least one 429. It sleeps 2s afterwards for bucket refill (`tests/rate-limit.spec.ts:4-22`). The limit (10 req/s per IP, burst 10) is defined in the gateway repo, not here Confirmed in api-gateway/config/settings/shared/ratelimits.json:2..
- Tests depend on seed data: at least 5 events, one with >=10 free seats, one with <10 seats left (`tests/api.spec.ts:18,43,65`). Bookings consume real seats and are not cleaned up, so repeated runs can exhaust seats and break the happy-path or UI tests.
- Async notification path (booking-api -> outbox -> event-publisher -> RabbitMQ -> notification-service) is polled up to 15s (`tests/ui.spec.ts:30-41`, `tests/web-server.spec.ts:47-58`).
- Contract assertions: 409 problem `title` "Not enough seats"; 400 problem `errors.quantity`; valid quantity 1..10 (0, -1, 11 rejected) (`tests/api.spec.ts:72-87`). Overview body has `degraded`, `bookings[]`, `notifications[]` with `bookingId` (`tests/web-server.spec.ts:53-55`).
- UI relies on `data-testid` attributes (event-card, book-button, email-input, quantity-input, submit-booking, booking-confirmation, booking-id, nav-my-bookings, overview-email-input, load-overview, booking-row, notification-row) (`tests/ui.spec.ts`); renaming them in the web repo breaks tests.
- CI retries 1 when `CI` is set; no CI workflow in this repo [TBD].

## Exposes
Nothing.

## Consumes
Via api-gateway (`API_URL`, KrakenD):
- GET /api/events, GET /api/events/{id}, POST /api/bookings, GET /api/bookings?email=, GET /api/notifications (`tests/api.spec.ts`)

Via web-server (`BASE_URL`):
- GET /health, GET / (SPA, expects `<div id="root">`), GET /api/me/overview?email=, /api proxy passthrough (`tests/web-server.spec.ts`)
- Browser UI flow (`tests/ui.spec.ts`)

## Data
None owned or read directly; all access is over HTTP.

## Configuration
`BASE_URL` (default web server on port 8080), `API_URL` (default gateway on port 8000), `CI` (`playwright.config.ts:7-8,15`).

## Entry points
- `playwright.config.ts`
- `tests/helpers.ts`
- `tests/api.spec.ts`, `tests/rate-limit.spec.ts`, `tests/web-server.spec.ts`, `tests/ui.spec.ts`
