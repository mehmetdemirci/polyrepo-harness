# Intent — Let customers cancel a booking and release the seats

## Problem
A customer who books seats cannot undo it. Bookings are write-only (`POST /bookings`, `GET /bookings`), so seats stay reserved forever and the concert's `availableSeats` never recovers (hub/services/booking-api.md "Exposes").

## Outcome
A customer can cancel one of their bookings from the "my bookings" view. The booking is marked cancelled, its seats are returned to the concert's `availableSeats` exactly once, and the overview shows it as cancelled.

## Affected users and systems
- Customers (identified only by email; nothing authenticates callers today, hub/system/overview.md "Known unknowns").
- booking-api: new cancel route, seat release (inverse of the conditional `$inc` in Repositories.cs:28-41), booking status. Owns `bookings` and `events`.
- api-gateway: new route in `endpoints.json`; CORS currently allows only GET, POST, OPTIONS (service.json:7), so a `DELETE` or `PUT` route also needs a CORS change. A `POST /api/bookings/{id}/cancel` would avoid the CORS change.
- web: cancel button in the SPA, `src/api.ts`, `types.ts`; the overview passes bookings through as `unknown[]`.
- e2e-tests: a cancel scenario.
- notification-service and event-publisher are NOT touched (no cancel event; decided).

## Constraints and non-goals
- Seats must never be oversold or double-released: cancelling twice must not return seats twice.
- Booking and any outbox message are written in one transaction (booking-api invariant).
- Non-goals: a `booking.cancelled` event or notification, refunds or payments, partial cancellation, cancellation deadlines, real authentication.

## Open questions
Answered by the user: all five recommendations accepted. Added to scope by the user: a Cancel button in web's bookings list, and an e2e test that cancels a booking and sees the seats come back. No notification or `booking.cancelled` event in this task.
- [x] Who may cancel, given there is no auth? Recommend: the caller must supply the booking's email (matched after trim and lowercase) with the booking id; a mismatch returns 404. Alternative: booking id alone (anyone with the id can cancel).
- [x] Soft or hard cancel? Recommend: soft, with `status: cancelled` and `cancelledAt` on the booking, kept in `GET /bookings` so history and the notification remain consistent. Alternative: delete the booking document.
- [x] Should cancellation notify the customer (a `booking.cancelled` outbox event, relayed by event-publisher, stored by notification-service)? Recommend: not in this task; ship cancel and seat release first, event in a follow-up. Including it adds notification-service and a new routing key to the contract.
- [x] Route shape? Recommend `POST /api/bookings/{id}/cancel` (no CORS change). Alternative `DELETE /api/bookings/{id}` (needs CORS change in api-gateway).
- [x] Can a customer cancel a booking for a concert that has already happened? Events do have `startsAt` (booking-api Documents.cs:12); decided: no time rule for now.
