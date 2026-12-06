# api-gateway

The API edge of the ticketing system: **KrakenD CE 3.0** on port 8000, configured with
[Flexible Configuration](https://www.krakend.io/docs/configuration/flexible-config/).
Only the routes and methods listed in `config/settings/shared/endpoints.json` are exposed.

## Layout

| File | What it holds |
|---|---|
| `krakend.tmpl` | The skeleton: service settings, extra config, the endpoint list. |
| `config/settings/shared/service.json` | Name, port, global timeout, CORS. |
| `config/settings/shared/endpoints.json` | One entry per route: endpoint, method, timeout, forwarded query strings and headers, backend key, backend path, rate limit key. |
| `config/settings/shared/ratelimits.json` | Named rate limit profiles. |
| `config/settings/<env>/backends.json` | Backend base URL per service key (`booking_api`, `notification_service`): `docker` uses container host names, `dev` reaches services run on the host with `dotnet run`. |
| `config/templates/endpoints.tmpl` | Renders each entry into a KrakenD endpoint. |
| `config/templates/cors.tmpl` | Renders the CORS block. |
| `config/partials/logging.json` | The logging block, included as is. |
| `start.sh` | Picks the settings folder from `APP_ENV` and starts KrakenD. |

Each settings file is available to the templates under its file name (`.endpoints.list`, `.backends.booking_api`).
A new route is one entry in `endpoints.json`; a new backend is one line in each environment's `backends.json`.

## Environments

KrakenD CE reads one settings folder, so the image build merges `config/settings/shared` with each
`config/settings/<env>` into `/etc/krakend/settings/<env>` and checks every one. At start, `APP_ENV`
(default `docker`) picks the folder; an unknown name stops the container. A new environment is a new
folder with its own `backends.json`.

## Routes

| Public endpoint | Backend path |
|---|---|
| `GET /api/events` | `GET /events` |
| `GET /api/events/{id}` | `GET /events/{id}` |
| `POST /api/bookings` | `POST /bookings`, **rate limited** (`create_booking`) |
| `GET /api/bookings?email=` | `GET /bookings` |
| `GET /api/notifications?email=` | `GET /notifications` |
| `GET /__health` | KrakenD's built-in health endpoint |

All endpoints use `no-op` encoding, so status codes (400/404/409 problem details) and bodies pass
through unchanged. Every endpoint forwards `X-Request-Id`; anything else is listed per entry
(`query_strings`, `headers`).

* **CORS** (`security/cors`): any origin, `GET/POST/OPTIONS`, exposes `X-Request-Id`.
* **Rate limit** (`qos/ratelimit/router`) on `POST /api/bookings`: 100 req/s for the endpoint and
  10 req/s (burst 10) per client IP, then `429 Too Many Requests`.
* **Timeouts**: 5 s global, 3 to 5 s per endpoint.

## Check

```bash
sh check.sh                                  # renders and checks every environment; writes .rendered/<env>/krakend.json
docker build -t ticketing-api-gateway .      # runs the same checks during the build
docker run --rm -p 8000:8000 -e APP_ENV=dev ticketing-api-gateway   # gateway in front of services run on the host
```
