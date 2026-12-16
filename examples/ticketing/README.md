# Ticketing demo

A small but realistic polyglot microservice system to try **polyrepo-harness** on. People browse events
(concerts with limited seats), book tickets, and get a confirmation notification asynchronously.

Each folder is meant to be its **own repository**. `make-demo.sh` turns them into eight independent
local git repos so polyrepo-harness can analyse them the way it would analyse your real service landscape,
and a ninth, `polyrepo/`, for the stack's compose file, which init makes the knowledge repo.

| Repo | Stack | Role |
|---|---|---|
| [`web/`](web) | React 19 + Vite SPA with SCSS components, Node 26 / Express 5 server (TypeScript) | Serves the SPA, its runtime config and `GET /api/me/overview`; proxies every other `/api/*` to the gateway |
| [`api-gateway/`](api-gateway) | KrakenD CE 3.0, Flexible Configuration | Edge for the APIs: routing, CORS, rate limiting, timeouts |
| [`booking-api/`](booking-api) | .NET 10, ASP.NET Core, MongoDB | Events and bookings; transactional outbox + write-time partitioning |
| [`event-publisher/`](event-publisher) | .NET 10 worker, MongoDB, RabbitMQ | Relays the outbox to RabbitMQ; partitioned across replicas |
| [`notification-service/`](notification-service) | .NET 10 Api + Worker, RabbitMQ, MongoDB | Worker consumes `booking.created` and stores notifications idempotently; Api serves them |
| [`e2e-tests/`](e2e-tests) | Playwright, TypeScript | The regression suite: user journeys end to end (API, web server, UI) against the running stack |
| [`functional-tests/`](functional-tests) | Node 26 test runner, `fetch`, no dependencies | Black-box functional tests of each feature's rules through the gateway |
| [`load-tests/`](load-tests) | k6 (`grafana/k6` image) | Load scenarios with latency and error-rate thresholds: mostly reads, and bounded bookings |

Versions are the current long-term-support lines: Node.js 26, .NET 10, MongoDB 9.0, RabbitMQ 4.4,
KrakenD 3.0.

## Architecture

```mermaid
flowchart LR
    user(["Browser"]) --> web["web (SPA + Express) :8080"]
    e2e["e2e-tests (Playwright): regression"] -.-> web
    e2e -.-> gw
    ft["functional-tests (node --test)"] -.-> gw
    load["load-tests (k6)"] -.-> gw
    web -- "GET /api/me/overview: 2 parallel calls" --> gw
    web -- "other /api/* proxied unchanged" --> gw["api-gateway (KrakenD) :8000"]

    gw -- "/api/events*, /api/bookings*" --> booking["booking-api (.NET) :8001"]
    gw -- "GET /api/notifications" --> napi["notification-service Api (.NET) :8081"]

    booking -- "1 transaction: seats, booking, outbox doc booking.created" --> mongo[("MongoDB rs0, db: ticketing")]
    pub0["event-publisher-0"] -- "reads outbox: partition % 2 == 0" --> mongo
    pub1["event-publisher-1"] -- "reads outbox: partition % 2 == 1" --> mongo
    pub0 -- "booking.created" --> rmq{{"RabbitMQ: exchange ticketing.events"}}
    pub1 -- "booking.created" --> rmq
    rmq -- "queue notifications.booking-created" --> nworker["notification-service Worker (.NET)"]
    rmq -. "rejected: dead-letter" .-> dlq[["notifications.booking-created.dlq"]]
    nworker -- "writes" --> nmongo[("MongoDB, db: notifications")]
    napi -- "reads" --> nmongo
```

### The booking flow

1. The browser posts to the web server's `/api/bookings`, which proxies it to KrakenD (rate limited),
   which forwards it to booking-api.
2. booking-api runs **one MongoDB transaction**: conditionally decrement `availableSeats` (409 if not
   enough), insert the booking, insert an **outbox** document with `type: "booking.created"`,
   a message `eventId` (UUID), and `partition = Murmur3(concertId) % 64`.
3. Each event-publisher replica reads only its partitions (`partition % replicas == index`), ordered by
   priority then age, publishes with publisher confirms, and deletes the outbox document after the ack.
4. The notification-service Worker receives the message, de-duplicates on the message id (at-least-once
   delivery), and stores a notification; the notification-service Api serves it.
5. The "My bookings" page calls the web server's `GET /api/me/overview`, which fetches
   `/api/bookings?email=` and `/api/notifications?email=` from the gateway in parallel and returns a
   partial (`degraded`) result if one of them fails.

### Scaling story

* **Write side.** booking-api maps each outbox document to a partition: `Murmur3_32(concertId) % 64`.
  All events of one concert share a partition.
* **Read side.** event-publisher replica `i` of `n` reads `partition % n == i`, highest `priority` first,
  then oldest first, publishes with confirms, deletes after the ack, and stops a batch at the first
  failure. Each replica logs its pending backlog and raises an Error (event id 5001) above a threshold.
* **Scaling out.** Drain the outbox, raise `Outbox:ReplicaCount` (`appsettings.<env>.json`) on every replica, and start replicas
  with `REPLICA_INDEX` 0..n-1 (a Kubernetes StatefulSet's pod ordinal works too).
* **Guarantees.** Per-concert ordering, no global ordering, at-least-once delivery with idempotent consumers.

Details: [event-publisher/README.md](event-publisher/README.md#scaling-story).

### A change that crosses repositories

Adding a booking cancellation (say `POST /api/bookings/{id}/cancel`) is a typical cross-repo change:

| Repo | Touched? | Why |
|---|---|---|
| booking-api | certainly | the endpoint, and restoring the seats in the same transaction |
| api-gateway | certainly | the gateway exposes only the routes listed in `config/settings/shared/endpoints.json`, so the new route must be added there (or the gateway answers 404) |
| web | certainly | a cancel button and its API call (proxied through the web server unchanged) |
| e2e-tests | certainly | API and UI coverage for the new flow |
| functional-tests | certainly | the cancellation's rules through the gateway: the seats come back, a second cancel is refused |
| load-tests | design choice | only if cancellations should be part of the booking load scenario |
| notification-service | design choice | only if cancellation emits a `booking.cancelled` event that should produce a notification (new binding, payload type and handler in the Worker) |
| event-publisher | design choice | only if the event set changes in a way the relay cares about, e.g. a new `priority` for urgent types; it relays any outbox `type` without code changes |

The hub records no test command for e2e-tests, functional-tests and load-tests: they need the whole system running. A plan that scopes one is refused at approval until you record the command that proves it, with `workspace.py set-repo <repo> --test "<cmd>"` (start the system first, as the [compose file](polyrepo/docker-compose.yml) does).

## Answer key

The service repositories deliberately don't document each other: these contracts are only visible in
code and config, which is what polyrepo-harness should discover.

| Contract | Where it lives |
|---|---|
| Public routes | api-gateway `config/settings/shared/endpoints.json` (rendered by `config/templates/endpoints.tmpl`): `GET /api/events`, `GET /api/events/{id}`, `POST /api/bookings` (rate limited), `GET /api/bookings?email=` → `booking_api`; `GET /api/notifications?email=` → `notification_service` |
| Backend hosts per environment | api-gateway `config/settings/<env>/backends.json`: in `docker`, `booking_api` = `booking-api:8001`, `notification_service` = `notification-api:8081` |
| Web server upstreams | web `server/src/application/overview.ts` + `server/src/infrastructure/gatewayClient.ts`: `GET /api/me/overview` calls the gateway's `/api/bookings?email=` and `/api/notifications?email=` in parallel; every other `/api/*` is proxied to the gateway (`server/src/infrastructure/gatewayProxy.ts`), whose URL is `server.gatewayUrl` in `server/config/config.<APP_ENV>.json` |
| SPA API usage | web `src/api.ts`: `/api/events`, `/api/events/{id}`, `POST /api/bookings`, `/api/me/overview`; and `src/config/runtimeConfig.ts`: `/api/config` (served by the web server itself) |
| `booking.created` producer | booking-api writes it to the `outbox` collection (`BookingApi.Application/Contracts/BookingCreated.cs`, `BookingApi.Infrastructure/Repositories.cs` `MongoOutboxWriter`) |
| `booking.created` relay | event-publisher publishes outbox documents to exchange `ticketing.events`, routing key = `type`, message-id = outbox `eventId`, headers `x-event-type`, `x-partition` (`EventPublisher.Application/OutboxMessageMapper.cs`, `EventPublisher.Infrastructure/RabbitMqPublisher.cs`) |
| `booking.created` consumer | notification-service Worker: queue `notifications.booking-created` bound to `ticketing.events` / `booking.created`, DLQ `notifications.booking-created.dlq` (`NotificationService.Infrastructure/Options.cs` `Topology`, `RabbitMqConsumer.cs`) |
| Duplicated event type | `BookingCreated` is declared in booking-api (`BookingApi.Application/Contracts/`) and again in notification-service (`NotificationService.Application/Contracts/`) (`bookingId`, `eventId`, `email`, `quantity`, `bookedAt`) – only convention keeps them aligned |
| Shared outbox | booking-api writes (`BookingApi.Infrastructure/Documents.cs` `OutboxDocument`) and event-publisher reads/deletes (`EventPublisher.Infrastructure/MongoOutboxStore.cs`) `ticketing.outbox` (`eventId`, `type`, `partition`, `priority`, `payload`, `createdAt`); both must agree on the document shape, and the partition count must not change while documents are pending |
| Idempotency key | the outbox `eventId` becomes the AMQP message-id, which the notification-service Worker stores under a unique index |
| Overloaded name | `eventId` is both the outbox/message id (UUID) and, inside the payload, the concert id |
| Test targets | e2e-tests call the web server (`BASE_URL`, :8080) and the gateway (`API_URL`, :8000); functional-tests the gateway (`API_URL`); load-tests the gateway (`BASE_URL`) |
| Environment selection | every app picks its config by one name: .NET hosts `DOTNET_ENVIRONMENT` → `appsettings.<env>.json`; web and api-gateway `APP_ENV` → `config.<env>.json` and `config/settings/<env>/`; compose uses `docker`, local runs `dev` |

## Run it with Docker Compose

Requires Docker with Compose v2. The compose file, [`polyrepo/docker-compose.yml`](polyrepo/docker-compose.yml), is in the knowledge repo and builds the repos beside it. Every app runs with its `docker` configuration (see the last row of the answer key). It is for local development only: MongoDB and RabbitMQ run without real credentials, so every port is bound to `127.0.0.1`.

```bash
(cd polyrepo && docker compose up -d --build --wait)
# web app: http://localhost:8080
curl http://localhost:8000/api/events
curl "http://localhost:8080/api/me/overview?email=someone@example.com"
```

| URL | |
|---|---|
| http://localhost:8080 | web server: SPA, `/api/me/overview`, `/api` proxy |
| http://localhost:8000 | KrakenD api-gateway |
| http://localhost:15672 | RabbitMQ management UI (`guest` / `guest`, local development only) |
| `mongodb://localhost:27017/?directConnection=true` | MongoDB (single-node replica set `rs0`) |

MongoDB runs as a single-node replica set because multi-document transactions require one; the
healthcheck runs `rs.initiate()` on first start. The two event-publisher replicas are declared as
explicit services (`event-publisher-0`, `event-publisher-1`) because `docker compose --scale` cannot
assign per-replica indexes; see [event-publisher/README.md](event-publisher/README.md#scaling-story).

Test suites (from the host, with the stack running), each its own repo; CI runs them in this order:

| Suite | Checks |
|---|---|
| [`functional-tests/`](functional-tests) | Each feature's rules through the gateway: no overselling under concurrency, bookings and notifications by email, validation problems, one notification per booking across both publisher replicas, routing, CORS, rate limiting |
| [`e2e-tests/`](e2e-tests) | Regression: the user journeys end to end, in the browser, through the web server and the gateway |
| [`load-tests/`](load-tests) | p95/p99 latency and error-rate thresholds under a mostly-read load and a bounded booking load (at most 150 seats) |

```bash
(cd functional-tests && npm test)
(cd e2e-tests && npm install && npx playwright install chromium && npx playwright test)
(cd load-tests && for s in read booking; do docker run --rm -i --network host grafana/k6:2.4.0 run - < scenarios/$s.js; done)
```

Each leaves the seed data usable for the others, so any order works. On Docker Desktop without host
networking, run k6 on the compose network instead (see [load-tests/README.md](load-tests/README.md#run)).

Stop and remove everything: `docker compose down -v` in `polyrepo/`.

## Turn it into separate repositories

```bash
./make-demo.sh                 # → $HOME/polyrepo-demo/ticketing
./make-demo.sh /tmp/demo       # custom target
./make-demo.sh --force         # delete and recreate existing service folders and polyrepo/, with its hub
```

This copies each service folder to `<target>/<service>`, runs `git init -b main` and makes one initial
commit in each. It makes `<target>/polyrepo` a repo too, with only `docker-compose.yml` (its build contexts
are the folders beside it, so `docker compose up --build` works there too): the team's repo before init,
without what init writes, so you run init yourself. It refuses to overwrite existing folders unless `--force` is given.

## Try polyrepo-harness on it

Install the plugin once ([Install](../../README.md#install)), then:

```bash
cd ~/polyrepo-demo/ticketing && claude
```

Then, inside Claude Code:

```text
/polyrepo:init ticketing
```

It asks first: this is setup 3 (existing repos side by side), the knowledge repo is named `polyrepo`, a root
`AGENTS.md` is up to you, and each repo's tasks start from `main` (one branch for all, or one per repo). A repo `polyrepo/` is here already, the compose file's: with your yes it becomes the
knowledge repo, and its file stays as it is:

```
~/polyrepo-demo/ticketing/
├── polyrepo/          the knowledge repo: docker-compose.yml, and now hub/, CLAUDE.md, AGENTS.md,
│                      and your marker .polyrepo.json (git-ignored)
└── api-gateway/  booking-api/  web/  …   the eight repos, unchanged
```

Commit the knowledge repo and, in a new session (the hub carries the context), start a task:

```text
/polyrepo:task Let customers cancel a booking and release the seats
```

polyrepo-harness analyses the eight repositories as one system: per-service overviews, the ecosystem map
(who calls whom, who publishes and consumes `booking.created`, the shared outbox collection), and the
workspace your agents work in from then on.

[The knowledge repo `/polyrepo:init` writes](polyrepo/) for these repos, and [a recorded run](../../docs/demo-run/) of that task, show what to expect, from the first question to the merge and the hub refresh.

To try team extensions on it (a secret scan, the e2e suites as a required check, a no-magic-strings rule), add [the team's extensions](polyrepo/README.md#the-teams-extensions) after `/polyrepo:init`.
