# web

The ticketing web app: a React 19 + TypeScript single-page app built with Vite and styled with SCSS
modules, served by a small Node 26 / Express 5 server (TypeScript, compiled with `tsc`) that also hosts
the app's own API endpoints.

## Pages

* **Events** (`#/events`) – events with seats left (`GET /api/events`).
* **Book** (`#/book/<eventId>`) – book 1–10 tickets with an email (`POST /api/bookings`).
* **My bookings** (`#/bookings?email=`) – bookings and confirmation notifications (`GET /api/me/overview`).

Key elements carry `data-testid` attributes (`event-card`, `book-button`, `email-input`,
`quantity-input`, `submit-booking`, `booking-confirmation`, `booking-id`, `nav-my-bookings`,
`overview-email-input`, `load-overview`, `booking-row`, `notification-row`, …) for end-to-end tests.

## SPA (`src`)

| Folder | |
|---|---|
| `src/components/` | One folder per component, each with its `.tsx` and `.module.scss`: `AppHeader`, `Button`, `EventCard`, `BookingTable`, `NotificationList`, `Form`, `Panel`, `Text`, `TextField` |
| `src/pages/` | The three pages, built only from components |
| `src/styles/` | `_tokens.scss` (colours, spacing, radii, font), `_mixins.scss`, `global.scss` |
| `src/config/` | Loads `GET /api/config` once at startup and provides it through `useConfig()` |

Components use tokens only: a colour or spacing value appears once, in `_tokens.scss`.

## Server (`server/src`)

| Route | |
|---|---|
| `GET /api/config` | The `public` part of `config.<APP_ENV>.json`: app name, environment, max tickets per booking |
| `GET /api/me/overview?email=` | Fetches the gateway's `/api/bookings?email=` and `/api/notifications?email=` **in parallel**, each with its own timeout, and returns `{ email, bookings, notifications, degraded, errors? }`. If one call fails the response is still `200` with that list empty and `degraded: true`; if both fail: `502`. Missing email: `400`. |
| `/api/*` (everything else) | Proxied to the gateway unchanged: method, path, query, body; the gateway's status, headers and body come back as they are |
| `GET /health` | Liveness |
| everything else | The built SPA from `dist/`, falling back to `index.html` |

`X-Request-Id` is reused (or generated), echoed on the response and forwarded to the gateway;
one JSON access-log line is written per request.

| Folder / file | |
|---|---|
| `server/src/http/` | Express routes (`/health`, `/api/me/overview`, SPA fallback) and middleware (request id, access log) |
| `server/src/application/` | The `/api/me/overview` aggregation: parallel loads, partial (`degraded`) results |
| `server/src/infrastructure/` | Gateway client for the overview's two lists, and the `/api/*` proxy to the gateway |
| `server/src/config/` | `loadConfig()`: reads and validates `server/config/config.<APP_ENV>.json` |
| `server/src/app.ts` | `createApp()`: wires the three together; `server.ts` loads the config and boots it |

The server only calls the API gateway at `server.gatewayUrl`.

## Configuration

One image runs in every environment: `APP_ENV` picks `server/config/config.<APP_ENV>.json` at startup.
A missing file, bad JSON or a missing key stops the server before it listens.

| File | Used by |
|---|---|
| `server/config/config.dev.json` | `npm run dev:server`, gateway on `localhost:8000` |
| `server/config/config.docker.json` | docker compose (`APP_ENV=docker`), gateway at `api-gateway:8000` |

Each file has two sections. `server` (`gatewayUrl`, `upstreamTimeoutMs`) stays on the server. `public`
(`appName`, `environment`, `maxTicketsPerBooking`) is what `GET /api/config` returns to the SPA.
A new environment is a new file.

| Env | Default | |
|---|---|---|
| `APP_ENV` | `dev` | which config file to load |
| `PORT` | `3000` | |
| `CONFIG_DIR` | `server/config/` | |
| `STATIC_DIR` | `dist/` | built SPA |

## Scripts

```bash
npm install
npm test             # compiles the server and runs its node:test suite against a fake gateway
npm run build        # SPA (dist/) + server (server/dist/)
npm start            # node server/dist/server.js
```

Local development needs two terminals and an API gateway on `localhost:8000`:

```bash
npm run dev:server   # terminal 1: web server on http://localhost:3000
npm run dev          # terminal 2: Vite on http://localhost:5173, proxies /api to :3000
```

## Docker

Multi-stage `node:26-alpine` build: the build stage compiles the SPA and server and runs the tests;
the runtime image contains only production dependencies (`express`) and runs as the non-root `node`
user with `node server/dist/server.js` on port 3000. The image holds every `config.<env>.json`; compose sets `APP_ENV=docker`.
