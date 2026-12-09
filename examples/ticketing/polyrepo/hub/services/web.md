---
repo: web
analyzed_commit: 1b7c52ae6067dc73aab46fba168df10b2a7a11c6
analyzed_at: 2026-12-09
role: React SPA plus Express server that serves it, aggregates the user's bookings and notifications, and proxies /api to the API gateway
publishes:
consumes:
http: GET /health, GET /api/config, GET /api/me/overview
calls: api-gateway
owns_data:
reads_data:
---
<!-- Front matter lists are comma separated and must match the sections below; query.py answers cross-repo questions from them. -->

# web

**Role:** Browser UI for events and bookings. Its Node server also serves the built SPA, exposes an overview aggregation endpoint, and forwards all other `/api/*` calls to the API gateway.
**Stack:** TypeScript 7, React 19, Vite 8, SCSS modules; Express 5 on Node >=26 (`package.json`).

## Build, run, test
- Install: `npm ci`
- Dev: `npm run dev:server` (builds the server, runs it with `APP_ENV=dev` on :3000), then `npm run dev` (Vite on :5173, proxies `/api` to :3000) (`package.json`, `vite.config.ts:10`).
- Build: `npm run build` (SPA to `dist/`, server to `server/dist/`).
- Test: `npm test` (builds the server, then `node --test server/dist/app.test.js`).
- Single test: `npm run build:server && node --test --test-name-pattern="<name>" server/dist/app.test.js`
- Docker: `Dockerfile` runs `npm run build && npm test` in the build stage, so a failing test fails the image build. The final image deletes `*.test.js` and runs as `node`.
- Compose service: `web`, `APP_ENV=docker`, host port 8080 to 3000 (`polyrepo/docker-compose.yml:105`).

## Gotchas for agents
- Route order matters (`server/src/app.ts:38-45`). `/api/config` and `/api/me/overview` are handled locally. Every other `/api/*` request is proxied. Any new `/api` route must be registered before the proxy (`app.ts:41`).
- `/api/me/overview` is not a gateway endpoint. It calls the gateway's `/api/bookings?email=` and `/api/notifications?email=` in parallel (`server/src/infrastructure/gatewayClient.ts:11-17`).
- Overview degrades instead of failing. If one list fails, the response is 200 with `degraded: true` and `errors.{bookings|notifications}`. It returns 502 only when both fail (`server/src/application/overview.ts:29-50`, `server/src/http/routes.ts:33`).
- Emails are trimmed and lower-cased before the gateway is called (`overview.ts:23`). A missing email returns 400 (`routes.ts:27`).
- The proxy streams request and response unchanged, drops hop-by-hop headers, and appends to `x-forwarded-for` (`server/src/infrastructure/gatewayProxy.ts:26-29`). If the gateway is unreachable it returns 502 `{error:"api-gateway unavailable"}` (`gatewayProxy.ts:47`).
- The SPA error parser accepts RFC 7807 problem details (`detail`, `errors`, `title`) or `{error}` (`src/api.ts:17-19`). Keep gateway errors in one of those shapes.
- `X-Request-Id` handling lives in `server/src/http/middleware.ts` and is forwarded on overview calls (`gatewayClient.ts:26`). Proxied calls forward the caller's headers.
- One image serves every environment. `APP_ENV` selects `server/config/config.<env>.json`, validated at boot. A bad or missing file makes the process exit 1 (`server/src/config/loadConfig.ts:37`, `server/src/server.ts:12-17`). The image defaults to `APP_ENV=dev` (`Dockerfile`), whose gateway URL points at localhost, while `config.docker.json` points at a compose-style host name. Compose sets `APP_ENV=docker` (`polyrepo/docker-compose.yml:111`), so there the gateway is the `api-gateway` compose service (`server/config/config.docker.json:3`).
- `maxTicketsPerBooking` comes from `/api/config` (`no-store`); the SPA falls back to 10 if the call fails (`src/config/runtimeConfig.ts:9`). booking-api enforces the same 1..10 range (`booking-api/src/BookingApi.Application/Services/BookingService.cs:23`); the gateway passes bodies through unchecked (`api-gateway/krakend.tmpl:8`). Change both values together.
- The SPA fallback is `GET /{*splat}`, so unknown non-API paths return index.html (`app.ts:45`).

## Exposes
- `GET /health` returns `{status:"ok"}` (`server/src/http/routes.ts:8`).
- `GET /api/config` returns the public config: appName, environment, maxTicketsPerBooking (`routes.ts:13`).
- `GET /api/me/overview?email=` returns `{email, bookings, notifications, degraded, errors?}` (`routes.ts:23`).
- `/api/*` (anything else) is proxied to the gateway (`app.ts:41`).
- Static SPA from `STATIC_DIR` (default `dist/`), with index.html fallback (`app.ts:44-45`).
- Client pages in `src/pages/`: Events, Book, MyBookings.

## Consumes
- API gateway over HTTP. The base URL is `server.gatewayUrl` in the config JSON (`server/config/config.docker.json` names host `api-gateway`; `gatewayProxy.ts:47` names it in the error).
- Gateway paths the SPA uses: `GET /api/events`, `GET /api/events/{id}`, `POST /api/bookings` (`src/api.ts:26-32`). The server itself calls `GET /api/bookings?email=` and `GET /api/notifications?email=` (`gatewayClient.ts:11-17`).
- Each overview upstream call has its own timeout, `upstreamTimeoutMs` (`gatewayClient.ts:27`).
- No broker or database.

## Data
None. It is stateless and owns no stores.

## Configuration
- Env vars: `APP_ENV` (default `dev`), `CONFIG_DIR`, `PORT` (default 3000), `STATIC_DIR`, `NODE_ENV` (`server/src/server.ts:9-20`, `Dockerfile`).
- Config JSON keys (`server/config/config.dev.json`, `config.docker.json`): `server.gatewayUrl`, `server.upstreamTimeoutMs`, `public.appName`, `public.environment`, `public.maxTicketsPerBooking`.

## Entry points
- `server/src/server.ts` (process main)
- `server/src/app.ts` (composition root, route order)
- `server/src/http/routes.ts`
- `src/main.tsx`, `src/App.tsx` (SPA)
- `src/api.ts` (browser API client)
- `server/src/app.test.ts` (tests)
