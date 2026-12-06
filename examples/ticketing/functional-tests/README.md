# functional-tests

Black-box functional tests of the ticketing system's rules, one feature at a time, through the KrakenD
api-gateway as any client sees it. Node 26's built-in test runner and `fetch`, no dependencies.
User journeys end to end (web UI, web server, booking happy path) are the regression suite's job:
[e2e-tests](../e2e-tests). These tests check the rules it does not.

| File | Rules it checks |
|---|---|
| `test/events.test.js` | Events listed by start time; `0 <= availableSeats <= capacity`; details match the list; unknown event is a 404 problem |
| `test/bookings.test.js` | Concurrent bookings for an event's last seats never oversell it (exactly as many `201` as seats, the rest `409`, then 0 seats left); a customer's list holds only their bookings, newest first; emails are trimmed and case-insensitive; quantity 1 and 10 are accepted and reserve exactly that many seats; unknown event on booking is a 404 problem; validation problems name the one failing field and come before the event lookup; the body must be JSON (`400` malformed, `415` other content type); listing bookings needs an email |
| `test/notifications.test.js` | One booking per event-publisher replica: each yields exactly one notification (still one after waiting), with the expected message and a message id, not the concert id, as `eventId`; notifications are found by trimmed, case-insensitive email and by no other; a blank email is a 400 problem |
| `test/gateway.test.js` | Unknown and backend-only paths are 404; other methods on a published route are 405 with `Allow`; CORS preflight allows any origin for the listed methods and headers and nothing else; `X-Request-Id` goes through and back; only `POST /api/bookings` is rate limited (30 parallel reads are all 200); `/__health` |

## Living with the other suites

* The gateway allows 10 `POST /api/bookings` per second per client IP. `lib/gateway.js` waits out a `429`
  and retries, and files run one at a time (`--test-concurrency=1`), so a test never fails on the rate limit.
* Bookings made only to test a rule take seats from the event with the most free seats. The oversell test
  sells out the nearly sold-out event with the fewest seats left (the seed has eight); once none has 1 to 6
  seats left it is skipped, until `docker compose down -v` resets the data. e2e-tests still finds what it
  needs: an event with 10+ free seats and one with fewer than 10.
* Every email is unique per run, so the suites can run in either order, and again on the same data.

## Configuration

| Env | Default | |
|---|---|---|
| `API_URL` | `http://localhost:8000` | KrakenD api-gateway |

## Run

With the stack running (`docker compose up -d --build --wait` in `../polyrepo`):

```bash
npm test
```
