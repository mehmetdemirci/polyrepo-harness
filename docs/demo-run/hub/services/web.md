---
repo: web
analyzed_commit: c83c5a48dc7fe9ab72f92a259a3390f71dbaa585
analyzed_at: 2026-12-04
role: React SPA plus Express server that aggregates a per-user overview and proxies /api/* to the API gateway
publishes:
consumes:
http: GET /health, GET /api/config, GET /api/me/overview, ANY /api/*
calls: api-gateway
owns_data:
reads_data:
---
<!-- Front matter lists are comma separated and must match the sections below; query.py answers cross-repo questions from them. -->

# web

**Role:** Serves the ticketing SPA, answers `GET /api/me/overview` by combining bookings and notifications, and forwards every other `/api/*` call unchanged to the API gateway.
**Stack:** TypeScript 7, React 19, Vite 8, Sass modules (SPA); Express 5 on Node >=26 (server) (`package.json`).

## Build, run, test
- Install: `npm ci`
- Dev: `npm run dev:server` (builds the server, runs it on :3000 with `APP_ENV=dev`), then `npm run dev` (Vite on :5173, proxies `/api` to :3000) (`vite.config.ts`).
- Build: `npm run build` (SPA to `dist/`, server to `server/dist/`).
- Start: `npm start`.
- Test: `npm test` runs three steps (`package.json:13`): `tsc -p tsconfig.test.json` and `node --test dist-test/seats.test.js` (SPA unit tests), then it builds the server and runs `node --test server/dist/app.test.js`. For a single test, build first and then pass `--test-name-pattern=<name>` to node on the compiled file. The test runner can't be invoked on the .ts source.
- SPA unit tests: `src/**/*.test.ts` are excluded from `tsconfig.json`; `tsconfig.test.json` compiles only the files listed in its `files` array (`src/seats.ts`, `src/seats.test.ts`) into git-ignored `dist-test/`. A new SPA test file must be added to that list and to the `npm test` command.
- Docker: multi-stage `Dockerfile`; `npm run build && npm test` run inside the image build, and the final image drops `*.test.js`.

## Gotchas for agents
- One image for every environment: `APP_ENV` picks `server/config/config.<APP_ENV>.json` (default `dev`). The server exits at boot on a missing or invalid config (`server/src/config/loadConfig.ts:37`, `server/src/server.ts:12`).
- `/api/me/overview` is an aggregation, not a proxy: it calls the gateway for bookings and notifications in parallel. If one fails it returns 200 with `degraded: true` and `errors`. It returns 502 only when both fail, and 400 when `email` is missing (`server/src/application/overview.ts:29`, `server/src/http/routes.ts:23`).
- Route order matters in `server/src/app.ts:38-45`: the specific `/api/config` and `/api/me/overview` routes sit before the catch-all `/api` proxy. Adding an `/api/me/...` route after the proxy would never be reached.
- The proxy forwards the original URL under the gateway base path, appends to `x-forwarded-for`, and returns 502 `{error: "api-gateway unavailable"}` on connection errors (`server/src/infrastructure/gatewayProxy.ts`).
- The overview calls pass `x-request-id` to the gateway. The `requestId` middleware reuses an incoming header, else generates one (`server/src/http/middleware.ts:10-14`).
- Emails are trimmed and lower-cased before being sent upstream (`overview.ts:23`).
- The SPA reads its limits (`maxTicketsPerBooking`, `appName`) at runtime from `/api/config`, not at build time (`src/config/runtimeConfig.ts`).
- The SPA's error parser accepts RFC 7807 problem details or `{error}` (`src/api.ts:17`). Downstream services must keep one of those shapes.
- Cancel is a plain proxied call, so the cancel endpoint on the gateway must accept `POST /bookings/{id}/cancel` with body `{email}` and return the Booking (`src/api.ts:33-37`). The SPA ignores the response body and reloads the overview (`src/pages/MyBookingsPage.tsx:39-46`).
- The Cancel button shows only when `status === "confirmed"`; the status strings `confirmed` and `cancelled` are a contract with the booking service (`src/components/BookingTable/BookingTable.tsx:30`, `src/types.ts:18`). All Cancel buttons are disabled while one cancel is in flight (`BookingTable.tsx:33`).
- The book page renders the seat count through `formatSeatsLeft` in `src/seats.ts`: exactly 1 gives "1 seat left", everything else "N seats left" (`src/pages/BookPage.tsx:64`). The e2e-tests UI test asserts that text.
- The server trims and lower-cases emails only in the overview; cancel sends `booking.email` as stored, untouched (`MyBookingsPage.tsx:39`).
- The gateway payload shapes (events, bookings, notifications) are only typed in `src/types.ts` (`Booking.cancelledAt?` is optional, set only on cancelled bookings, `src/types.ts:20`); the server treats the lists as `unknown[]`. [TBD: the contracts are owned by api-gateway and the services behind it.]

## Exposes
- `GET /health` -> `{status:"ok"}` (`server/src/http/routes.ts:8`)
- `GET /api/config` -> public config, `no-store` (`routes.ts:13`)
- `GET /api/me/overview?email=` -> `{email, bookings, notifications, degraded, errors?}` (`routes.ts:23`)
- `/api/*` (any other) -> proxied to the gateway (`server/src/app.ts:41`)
- Static SPA from `STATIC_DIR`; every other GET falls back to `index.html` (`app.ts:44-45`)
- No events published.

## Consumes
- api-gateway over HTTP: `GET /api/bookings?email=`, `GET /api/notifications?email=` (`server/src/infrastructure/gatewayClient.ts:11-17`), plus the proxied browser calls the SPA makes: `GET /events`, `GET /events/{id}`, `POST /bookings` (`src/api.ts:26-32`), and `POST /bookings/{id}/cancel` (`src/api.ts:33-37`; the browser path is `/api/bookings/{id}/cancel`).
- No broker or database.

## Data
None owned or read. The server holds no state.

## Configuration
- Env: `APP_ENV`, `CONFIG_DIR`, `PORT` (default 3000), `STATIC_DIR` (`server/src/server.ts`).
- Config file keys (`server/config/config.<env>.json`; `config.dev.json` and `config.docker.json` exist): `server.gatewayUrl`, `server.upstreamTimeoutMs`, `public.appName`, `public.environment`, `public.maxTicketsPerBooking` (`loadConfig.ts:67-71`).

## Entry points
- `server/src/server.ts` (process main)
- `server/src/app.ts` (`createApp`, route registration)
- `server/src/http/routes.ts`
- `src/main.tsx`, `src/App.tsx`, `src/pages/` (SPA; My bookings list with Cancel: `src/pages/MyBookingsPage.tsx`, `src/components/BookingTable/BookingTable.tsx`)
- `src/api.ts` (all browser HTTP calls)
