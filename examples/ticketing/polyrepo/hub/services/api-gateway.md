---
repo: api-gateway
analyzed_commit: 50d8e843a130d6e8446f1f2d0a5271c6d5826d2a
analyzed_at: 2026-12-09
role: KrakenD edge gateway exposing a fixed set of /api routes and proxying them to booking-api and notification-service
publishes:
consumes:
http: GET /api/events, GET /api/events/{id}, POST /api/bookings, GET /api/bookings, GET /api/notifications, GET /__health
calls: booking-api, notification-service
owns_data:
reads_data:
---
<!-- Front matter lists are comma separated and must match the sections below; query.py answers cross-repo questions from them. -->

# api-gateway

**Role:** Public API edge of the ticketing system; routes, rate limits and CORS only, no business logic.
**Stack:** KrakenD CE (image `krakend:3.0.6`, config schema v3.0) with Flexible Configuration templates (`Dockerfile:1`, `krakend.tmpl:2`).

## Build, run, test
- Render and check all environments (needs Docker): `sh check.sh`. Output goes to `.rendered/<env>/krakend.json` (`check.sh:3-4`).
- Build image (also runs `krakend check` per environment): `docker build -t ticketing-api-gateway .` (`Dockerfile:16-21`).
- Run against services on the host: `docker run --rm -p 8000:8000 -e APP_ENV=dev ticketing-api-gateway` (`README.md:56`).
- Compose service: `api-gateway`, `APP_ENV=docker`, port 8000 (`polyrepo/docker-compose.yml:96`).
- No unit tests; `check.sh` is the only validation. A single environment cannot be selected: it loops over every folder in `config/settings/` (`check.sh:8`).

## Gotchas for agents
- Allowlist gateway: a route is reachable only if it has an entry in `config/settings/shared/endpoints.json`. A new backend route needs an entry there; a new backend service needs a line in every `config/settings/<env>/backends.json` (`README.md:22`).
- Backend keys in `endpoints.json` (`booking_api`, `notification_service`) must exist in each env's `backends.json`, or rendering breaks (`config/templates/endpoints.tmpl:18`).
- `APP_ENV` defaults to `docker`; an unknown value exits the container (`start.sh:4-8`). Each environment folder is merged with `shared` at image build, so editing settings requires a rebuild (`Dockerfile:16-21`).
- Only `X-Request-Id` plus per-entry `headers` and `query_strings` are forwarded; anything else is dropped. `POST /api/bookings` forwards `Content-Type` only. `GET /api/bookings` forwards only the `email` query string (`config/settings/shared/endpoints.json:7-11`, `config/templates/endpoints.tmpl:9-12`).
- `no-op` encoding: backend status codes and bodies pass through unchanged (`krakend.tmpl:8`, `config/templates/endpoints.tmpl:7`).
- Rate limit applies only to `POST /api/bookings`: 100 req/s per endpoint, 10 req/s (capacity 10) per client IP, then 429 (`config/settings/shared/ratelimits.json:2`, `README.md:47-48`). With `strategy: ip` behind another proxy, the client IP seen may be the proxy's: [TBD] whether a trusted-proxy setting or upstream header is configured (nothing in this repo's config sets one).
- CORS allows any origin and only GET/POST/OPTIONS; other methods (PUT/DELETE) are not allowed and not routed (`config/settings/shared/service.json:5-11`).
- `cache_ttl` is `0s`, so there is no gateway caching (`krakend.tmpl:7`).
- Backend hostnames and ports are in the docker/dev `backends.json`; they must match the compose service names and ports: today `booking-api:8001` and `notification-api:8081` do (`config/settings/docker/backends.json:2-3`, `polyrepo/docker-compose.yml:54,59,78,83`).

## Exposes
All routes defined in `config/settings/shared/endpoints.json`, rendered by `config/templates/endpoints.tmpl`; port 8000 (`config/settings/shared/service.json:3`).

| Public | Backend | Timeout |
|---|---|---|
| `GET /api/events` | booking_api `GET /events` | 3s |
| `GET /api/events/{id}` | booking_api `GET /events/{id}` | 3s |
| `POST /api/bookings` | booking_api `POST /bookings` (rate limited) | 5s |
| `GET /api/bookings?email=` | booking_api `GET /bookings` | 3s |
| `GET /api/notifications?email=` | notification_service `GET /notifications` | 3s |
| `GET /__health` | KrakenD built-in | n/a |

`/__health` is the KrakenD default (`README.md:40`); it is not defined in this repo's config. No events are published.

## Consumes
- booking-api (key `booking_api`) and notification-service (key `notification_service`) over HTTP (`config/settings/docker/backends.json:2-3`, `config/settings/dev/backends.json`).
- Host `notification-api` is the notification-service repo's `api` target (`polyrepo/docker-compose.yml:78-79`); host `booking-api` is the booking-api repo (`polyrepo/docker-compose.yml:54-55`).
- No queues or topics.

## Data
None. It is stateless and has no datastore.

## Configuration
- Env: `APP_ENV` (default `docker`; `dev` available), `FC_ENABLE`, `FC_TEMPLATES`, `FC_PARTIALS`, `FC_SETTINGS` (set by `Dockerfile:4-7`, `start.sh:4`).
- Settings files: `service.json` (name, port, timeout, cors), `endpoints.json`, `ratelimits.json`, `<env>/backends.json` under `config/settings/`.
- Logging block: `config/partials/logging.json`.

## Entry points
- `krakend.tmpl`
- `start.sh`
- `config/templates/endpoints.tmpl`
- `config/templates/cors.tmpl`
- `config/settings/shared/endpoints.json`
- `Dockerfile`
- `check.sh`
