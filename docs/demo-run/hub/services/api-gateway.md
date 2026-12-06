---
repo: api-gateway
analyzed_commit: c2801cf83074692575dbc7f97d1136c72e3c1ef6
analyzed_at: 2026-12-04
role: KrakenD edge gateway exposing a fixed set of /api routes and proxying them to booking and notification backends
publishes:
consumes:
http: GET /api/events, GET /api/events/{id}, POST /api/bookings, GET /api/bookings, POST /api/bookings/{id}/cancel, GET /api/notifications, GET /__health
calls: booking-api, notification-service
owns_data:
reads_data:
---
<!-- Front matter lists are comma separated and must match the sections below; query.py answers cross-repo questions from them. -->

# api-gateway

**Role:** Public API edge of the ticketing system; routes, CORS, rate limiting and timeouts only, no business logic.
**Stack:** KrakenD CE 3.0 (image `krakend:3.0.6`) with Flexible Configuration templates, shell scripts (`Dockerfile:1`, `README.md:3`).

## Build, run, test
- Render and check all environments (needs Docker): `sh check.sh`; output in `.rendered/<env>/krakend.json` (`check.sh:3-4`).
- Build image (runs the same checks, fails on a bad env): `docker build -t ticketing-api-gateway .` (`Dockerfile:16-21`).
- Run against services on the host: `docker run --rm -p 8000:8000 -e APP_ENV=dev ticketing-api-gateway` (`README.md:56`).
- No unit tests; `krakend check -t` is the only test. A single environment cannot be checked alone with `check.sh` (it loops all of them).

## Gotchas for agents
- Adding a route is one entry in `config/settings/shared/endpoints.json`; anything not listed is not exposed (`README.md:5`).
- Adding a backend means one line in every `config/settings/<env>/backends.json`; the key is referenced by `backend` in endpoints.json.
- Every endpoint uses `no-op` encoding, so backend status codes and bodies pass through unchanged (`config/templates/endpoints.tmpl:7`).
- Only `X-Request-Id` plus per-entry `headers` and `query_strings` are forwarded; others are dropped, e.g. `GET /api/bookings` forwards only `email` (`config/templates/endpoints.tmpl:9-12`, `config/settings/shared/endpoints.json:10-11`).
- Non-GET methods get an explicit backend `method` (`config/templates/endpoints.tmpl:20-22`); CORS allows only GET, POST, OPTIONS (`config/settings/shared/service.json:7`), so PUT/DELETE routes need a CORS change too. Cancel is deliberately a POST for this reason (`config/settings/shared/endpoints.json:12`).
- Cancel (`POST /api/bookings/{id}/cancel`) forwards only Content-Type and X-Request-Id; the email is expected in the JSON body, not a query string (`config/settings/shared/endpoints.json:12-14`). It is not rate limited, unlike POST /api/bookings.
- Rate limit on POST /api/bookings: 100 req/s per endpoint, 10 req/s burst 10 per client IP (`config/settings/shared/ratelimits.json:2`).
- CORS allows any origin (`config/settings/shared/service.json:6`).
- `cache_ttl` is `0s` (`krakend.tmpl:7`).
- Settings are one folder per env built into the image; unknown `APP_ENV` exits 1 (`start.sh:5-8`). Default `docker`.
- Backend host naming mismatch: config key `notification_service` but docker host is `notification-api`; workspace repo is `notification-service` (docker-compose.yml:77-78).

## Exposes
All defined in `config/settings/shared/endpoints.json`, rendered by `config/templates/endpoints.tmpl`.
| Public | Backend | Timeout |
|---|---|---|
| GET /api/events | booking_api GET /events | 3s |
| GET /api/events/{id} | booking_api GET /events/{id} | 3s |
| POST /api/bookings (rate limited, forwards Content-Type) | booking_api POST /bookings | 5s |
| GET /api/bookings?email= | booking_api GET /bookings | 3s |
| POST /api/bookings/{id}/cancel (body: email, forwards Content-Type) | booking_api POST /bookings/{id}/cancel | 5s |
| GET /api/notifications?email= | notification_service GET /notifications | 3s |
| GET /__health | KrakenD built-in | - |

booking-api implements `/bookings/{id}/cancel` (booking-api/src/BookingApi.Api/Endpoints.cs:23).

No events published.

## Consumes
- booking-api (`booking_api`) at port 8001 (`config/settings/docker/backends.json:2`).
- notification service (`notification_service`) at port 8081, container name `notification-api` (`config/settings/docker/backends.json:3`).
- `dev` env points both at the Docker host on the same ports (`config/settings/dev/backends.json`).
- No queues or topics.

## Data
None; stateless.

## Configuration
- Env: `APP_ENV` (default `docker`), `FC_ENABLE`, `FC_SETTINGS`, `FC_TEMPLATES`, `FC_PARTIALS`, `FC_OUT` (`Dockerfile:4-7`, `start.sh:4`).
- Settings files: `service.json` (name, port, timeout, cors), `ratelimits.json`, `endpoints.json`, per-env `backends.json`.
- Logging block: `config/partials/logging.json`.

## Entry points
- `krakend.tmpl`
- `start.sh`
- `config/templates/endpoints.tmpl`
- `config/templates/cors.tmpl`
- `Dockerfile`
