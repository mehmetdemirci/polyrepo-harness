# Intent — Add admin-cli: support CLI listing a customer's bookings by email

## Problem
Support has no quick way to see a customer's bookings, cancelled ones included, without calling the API by hand or opening MongoDB.

## Outcome
A new repo `admin-cli`: `admin-cli bookings <email>` prints that customer's bookings, newest first, each with its `cancelledAt` when cancelled.

## Affected users and systems
- Support staff (new users of the CLI).
- New repo `admin-cli`. It calls api-gateway `GET /api/bookings?email=`, which proxies booking-api `GET /bookings` (hub/services/api-gateway.md, booking-api.md). Read only: no existing repo changes, no contract changes.

## Constraints and non-goals
- Non-goals: cancelling or creating bookings, auth, changes to booking-api, the gateway or web.
- The gateway only exposes `GET /api/bookings` with `email`; the CLI uses nothing else.

## Open questions
- [x] Gateway or booking-api directly? Answer: the gateway, `http://localhost:8000`, overridable by `--api-url` / `ADMIN_CLI_API_URL`.
- [x] Output? Answer: human table by default plus `--json`.
- [x] Dependencies and minimum Node? Answer: no dependencies (built-in `fetch`, `node:test`); `engines.node >=26`, like web, because CI runs Node 26.
