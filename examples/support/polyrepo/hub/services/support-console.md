---
repo: support-console
status: planned
role: Internal web app and server that shows a customer's bookings and loyalty points by email
publishes:
consumes:
http: GET /healthz, GET /, GET /api/customers/{email}
calls: ticketing:api-gateway, loyalty:points-api
owns_data:
reads_data:
---
<!-- Planned by task feature-001; /polyrepo:refresh replaces this from the merged code. -->

# support-console

**Role (planned):** One screen for support agents: enter an email, see the customer's bookings (with event titles) and loyalty points balance.
**Stack (planned):** Node.js, `node:http`, `node --test`, no database.

## Build, run, test
- Test: `npm test`; run: `npm start` (port 8201, planned).

## Exposes
- `GET /`, `GET /healthz`, `GET /api/customers/{email}` (planned).

## Consumes
- ticketing api-gateway: `GET /api/bookings?email=`, `GET /api/events/{id}` (`BOOKINGS_BASE_URL`).
- loyalty points-api: `GET /points/{email}` (`POINTS_BASE_URL`).

## Gotchas for agents
- No authentication by decision of task feature-001: internal network only.
- Read-only: GET calls only to upstreams.
