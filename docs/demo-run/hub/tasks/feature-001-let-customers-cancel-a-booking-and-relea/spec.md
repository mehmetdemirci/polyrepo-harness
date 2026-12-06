# Spec — Let customers cancel a booking and release the seats

## Acceptance criteria
- AC-1: `POST /bookings/{id}/cancel` with body `{email}` on a confirmed booking returns 200 with the booking as `status: "cancelled"` and a `cancelledAt` timestamp; the booking stays in `GET /bookings`. Proven by a booking-api unit test (`BookingServiceTests`, fakes).
- AC-2: Cancelling returns the booking's `quantity` to the event's `availableSeats`, in the same transaction as the status change. Proven by a booking-api unit test (seats before, after booking, after cancel).
- AC-3: Cancelling twice releases seats once: the second call returns 409 "Booking already cancelled" and `availableSeats` is unchanged. Proven by a booking-api unit test; the status change is a conditional update on `status == confirmed`, so concurrent cancels cannot double-release.
- AC-4: An unknown booking id, or an email that does not match the booking (compared after trim and lowercase), returns 404 problem details and changes nothing; a missing email returns 400. Proven by booking-api unit tests.
- AC-5: The gateway exposes `POST /api/bookings/{id}/cancel` to booking-api `POST /bookings/{id}/cancel`, forwarding `Content-Type`, with no CORS change. Proven by `sh check.sh` (renders and checks all envs; needs Docker) and by AC-8 through the gateway.
- AC-6: The bookings list in web shows a Cancel button on confirmed bookings only; clicking it cancels through `POST /api/bookings/{id}/cancel`, then reloads the overview so the row shows `cancelled` without a button; an API error is shown in the page. Proven by the e2e UI test (AC-9) and by web's `npm test` (build) passing; web has no SPA unit-test setup, so none is added.
- AC-7: Nothing is published to the outbox, and notification-service and event-publisher are unchanged. Proven by a booking-api unit test (the outbox writer receives no message on cancel).
- AC-8: e2e (API via gateway): book 2 seats, then cancel, then `GET /api/events/{id}` shows `availableSeats` back to its pre-booking value; a second cancel gives 409; a wrong email gives 404. Proven by a new test in `e2e-tests/tests/api.spec.ts`, run with `npm test` against the compose stack (kept running by the user).
- AC-9: e2e (UI): book in the UI, open My bookings, click Cancel on the row, see status `cancelled` and no Cancel button. Proven by a new test in `e2e-tests/tests/ui.spec.ts`, run with `npm test` against the stack.
- AC-10 (PR review): cancelling a booking whose event has started (`startsAt` <= now) returns 409 problem details "event has already started", leaves the booking `confirmed` and `availableSeats` unchanged, and publishes nothing. Order of checks: 400 missing email, 404 unknown id or other email's booking, 409 event started, 409 already cancelled. A booking of a future event still cancels as in AC-1 to AC-3. Proven by booking-api unit tests with `FixedTime` (past event, event starting exactly now, future event).

## Behaviour
- Given a confirmed booking of 2 seats for a concert with 10 free, When the customer cancels with the booking's email, Then the booking is cancelled and the concert has 12 free (AC-1, AC-2).
- Given that booking is cancelled, When cancel is called again, Then 409 and still 12 free (AC-3).
- Given another customer's email, When cancel is called, Then 404 (AC-4).
- Given a booking for a concert that already started, When cancel is called with the right email, Then 409 and the booking stays confirmed with seats unchanged (AC-10).
- Cancel needs no quantity. Time rule (reversed by the PR review, was "no time rule"): no cancel once the event has started.

## Contracts
| Contract | Change | Producers | Consumers |
|---|---|---|---|
| booking-api `POST /bookings/{id}/cancel` (new), body `{email}`; 200 booking, 400, 404, 409 (already cancelled, or event started) | new route | booking-api | api-gateway |
| gateway `POST /api/bookings/{id}/cancel` (new) | new route in `endpoints.json`, no CORS change | api-gateway | web (browser, via proxy), e2e-tests |
| Booking `status` gains `"cancelled"`; `cancelledAt` added (absent while confirmed) | additive | booking-api (`GET /bookings`, cancel response) | web `types.ts` and `BookingTable`; web overview passes bookings through as `unknown[]`; e2e-tests |
| MongoDB `bookings` (`status`, new `cancelledAt`), `events.availableSeats` (incremented on cancel) | additive field; a second write path in the same owner | booking-api | booking-api only |
| `booking.created` / outbox | unchanged | - | - |

`query.py graph bookings` shows api-gateway → booking-api, which owns events, bookings and outbox. This task adds edges on the first two only; notification-service and event-publisher stay outside it.

```mermaid
flowchart LR
  web --> api_gateway["api-gateway"] --> booking_api["booking-api"]
  booking_api ---|owns| bookings[("bookings")]
  booking_api ---|owns| events[("events")]
  e2e_tests["e2e-tests"] --> api_gateway
  e2e_tests --> web
```

## Open questions
- [x] Second cancel of the same booking: 409 (surfaces a double click) or an idempotent 200? I chose 409; tell me if you prefer 200.
