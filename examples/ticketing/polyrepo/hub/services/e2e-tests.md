---
repo: e2e-tests
analyzed_commit: a312113a13175cac6c99289c76583b8bc541de41
analyzed_at: 2026-12-05
role: Playwright regression suite running user journeys against the running ticketing stack
publishes:
consumes:
http:
calls: api-gateway, web
owns_data:
reads_data:
---
<!-- Front matter lists are comma separated and must match the sections below; query.py answers cross-repo questions from them. -->

# e2e-tests

**Role:** Black-box end-to-end regression suite (API, web server, UI) run from the host against a running docker compose stack.
**Stack:** TypeScript, Playwright Test 1.65.2, Chromium only, Node types 26, TypeScript 7.0.2 (`package.json:12-16`).

## Build, run, test
- Prerequisite: stack up via `docker compose up -d --build` in `../polyrepo` (`README.md:5`).
- Setup: `npm install` then `npx playwright install chromium` (`README.md:26-27`).
- All: `npm test` (`package.json:6`). API only: `npm run test:api`. UI only: `npm run test:ui`. Report: `npm run report`. Typecheck: `npm run typecheck`.
- Single test: `npx playwright test tests/api.spec.ts -g "returns 409"` (standard Playwright flags).
- CI: retries 1 when `CI` is set, otherwise 0 (`playwright.config.ts:15`). [TBD] no CI workflow file in repo.

## Gotchas for agents
- Serial on purpose (`workers: 1`): the rate-limit spec would starve other specs of `POST /api/bookings` (`playwright.config.ts:12-14`). It sleeps 2s afterwards to refill the bucket (`tests/rate-limit.spec.ts:22`).
- Tests assume seed data: at least 5 events, one with >=10 free seats and one with <10 free (`tests/api.spec.ts:18,43,65`). Bookings consume seats and the DB is not reset, so repeated runs can exhaust seats and break the happy path.
- Rate limit is assumed to be 10 req/s per IP with burst 10 in the gateway (`tests/rate-limit.spec.ts:4`); the burst uses quantity 0 so no seats are consumed.
- Asynchronous notification is polled up to 15 s (`tests/web-server.spec.ts:57`, `tests/ui.spec.ts:39`); the chain is booking-api, outbox, event-publisher, RabbitMQ, notification-service (`tests/ui.spec.ts:30`).
- Contract assertions: 409 problem title "Not enough seats"; 400 problem `errors.quantity`; quantity valid range is 1..10 (0, -1, 11 rejected) (`tests/api.spec.ts:73,79,87`).
- UI relies on `data-testid` attributes: event-card, book-button, email-input, quantity-input, submit-booking, booking-confirmation, booking-id, nav-my-bookings, overview-email-input, load-overview, booking-row, notification-row (`tests/ui.spec.ts`). Renaming them in the frontend breaks this suite.
- Overview test requires `degraded === false` (`tests/web-server.spec.ts:53`).

## Exposes
Nothing. Tests only.

## Consumes
Black-box HTTP calls (no repo names confirmed from code; service names below come from comments in `playwright.config.ts:4-5`):
- KrakenD api-gateway (`API_URL`): `GET /api/events`, `GET /api/events/{id}`, `POST /api/bookings`, `GET /api/bookings?email=`, `GET /api/notifications` (`tests/api.spec.ts`).
- `web` server (`BASE_URL`): `GET /health`, `GET /`, `/api/*` proxy, `GET /api/me/overview?email=` (`tests/web-server.spec.ts`).
- Real browser UI at `BASE_URL` (`tests/ui.spec.ts`).
- Workspace repos: the gateway is `api-gateway`; the "web server" is the Express server in `web` (it serves `/health` and `/api/me/overview`, see hub/services/web.md).

## Data
Owns none. Creates bookings (and, indirectly, notifications) with unique emails `<prefix>-<ts>-<rand>@example.com` (`tests/helpers.ts:21`); never cleans up.

## Configuration
`BASE_URL` (default localhost:8080), `API_URL` (default localhost:8000), `CI` (`playwright.config.ts:7-8,15`).

## Entry points
- `playwright.config.ts`
- `tests/helpers.ts`
- `tests/api.spec.ts`, `tests/rate-limit.spec.ts`, `tests/web-server.spec.ts`, `tests/ui.spec.ts`
