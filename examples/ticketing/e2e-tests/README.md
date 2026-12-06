# e2e-tests

End-to-end tests for the ticketing system with **Playwright + TypeScript** (Chromium only).
This is the system's **regression suite**: its user journeys, end to end.
They run from the host against a running stack (`docker compose up -d --build` in `../polyrepo`).

| Spec | What it checks |
|---|---|
| `tests/api.spec.ts` | Through KrakenD: list/get events, booking happy path, 409 on overbooking, 400 on invalid quantity/email, notifications validation |
| `tests/rate-limit.spec.ts` | Burst of 30 `POST /api/bookings` → at least one `429` (uses invalid quantities so no seats are consumed) |
| `tests/web-server.spec.ts` | Web server: health, SPA, `/api` proxy passes gateway responses through, `GET /api/me/overview` aggregates a booking and – polling up to 15 s – its notification |
| `tests/ui.spec.ts` | Book 2 tickets in the web UI, open "My bookings", see the booking and – polling up to 15 s – the asynchronously created notification |

Tests run serially (`workers: 1`) so the rate-limit burst cannot starve the other tests.

## Configuration

| Env | Default | |
|---|---|---|
| `BASE_URL` | `http://localhost:8080` | web server: SPA, `GET /api/me/overview`, `/api` proxy |
| `API_URL` | `http://localhost:8000` | KrakenD api-gateway |

## Run

```bash
npm install
npx playwright install chromium
npx playwright test            # list + HTML reporter
npx playwright show-report
```
