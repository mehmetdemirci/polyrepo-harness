# Spec — Add admin-cli: support CLI listing a customer's bookings by email

## Acceptance criteria
- AC-1: `admin-cli bookings <email>` requests `GET <api-url>/api/bookings?email=<email>` (email URL-encoded) and prints each booking's id, event id, quantity, status and `cancelledAt`; proven by a `node:test` unit test against a local stub HTTP server (admin-cli).
- AC-2: a cancelled booking shows its `cancelledAt`; a confirmed booking (field absent) shows `-`; `--json` prints the response body unchanged; proven by unit tests (admin-cli).
- AC-3: a customer with no bookings prints `No bookings for <email>` and exits 0; proven by a unit test.
- AC-4: a missing email argument, a non-2xx response (message from the problem-details `detail`/`title`) or an unreachable API prints one error line to stderr and exits non-zero; proven by unit tests.
- AC-5: against the running compose stack, a booking made and then cancelled through the API is listed with a `cancelledAt`; proven by `test/stack.test.js` in admin-cli, which runs the CLI against the stack when `ADMIN_CLI_API_URL` is set, executed during `/polyrepo:verify`.

## Behaviour
- Given a customer with one confirmed and one cancelled booking, when support runs `admin-cli bookings a@b.co`, then both are listed, newest first, only the cancelled one with a `cancelledAt` (AC-1, AC-2).

## Contracts
Consumes the existing `GET /api/bookings?email=` (api-gateway to booking-api `GET /bookings`). No contract is changed or added; no producers or consumers change.

| Contract | Change | Producers | Consumers |
|---|---|---|---|
| GET /api/bookings?email= | none (new read-only consumer: admin-cli) | booking-api via api-gateway | web, e2e-tests, admin-cli |

```mermaid
flowchart LR
  admin_cli["admin-cli (new)"] --> api_gateway["api-gateway"]
  api_gateway --> booking_api["booking-api"]
  booking_api --- bookings[("bookings")]
```

## Open questions
- [x] Answered in intent.md: gateway, table plus `--json`, no dependencies, Node >=26.
