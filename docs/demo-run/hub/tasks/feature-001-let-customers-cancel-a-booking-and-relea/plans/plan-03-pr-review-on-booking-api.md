---
repos: booking-api, api-gateway, web, e2e-tests
---
# Plan — Let customers cancel a booking and release the seats

## Scope
- booking-api: cancel use case, repositories, route, error mapping.
- api-gateway: one route in `endpoints.json`.
- web: `api.cancelBooking`, Cancel button, page wiring.
- e2e-tests: API and UI cancel tests.
- Not in scope: notification-service, event-publisher, docker-compose.yml.

## Steps
Order is additive, consumers last: booking-api, then api-gateway, then web, then e2e-tests. Each can deploy before the next, because nothing calls the new route until web does.

1. **booking-api**
   - `BookingDocument` gets `[BsonIgnoreExtraElements]` (so a rollback can still read cancelled documents).
   - `Booking` gains `CancelledAt` (nullable) and `StatusCancelled = "cancelled"`; `BookingDocument` gets `cancelledAt`.
   - `IBookingRepository.TryCancelAsync(id, email, cancelledAt)` returns `Cancelled(booking) | NotFound | AlreadyCancelled`. It is a `FindOneAndUpdate` on `{_id, email, status: confirmed}` that sets status and `cancelledAt` and joins the session. On no match, a follow-up lookup tells NotFound (missing id or email mismatch) from AlreadyCancelled.
   - `IEventRepository.ReleaseSeatsAsync(eventId, quantity)`: `$inc availableSeats +quantity`.
   - `BookingService.CancelBookingAsync(id, email)`: validate email (400), then run both calls in one `ITransactionRunner.ExecuteAsync`; no outbox write. Add `BookingNotFoundException` (404) and `BookingAlreadyCancelledException` (409) to Domain and map them in `DomainExceptionHandler`.
   - **PR review (AC-10):** `IBookingRepository.GetByIdAndEmailAsync(id, email)` (read only; null = NotFound). `CancelBookingAsync` first reads the booking (404), then `events.GetAsync(booking.EventId)` (missing: `EventNotFoundException`), and throws new `EventStartedException` (Domain, mapped to 409 in `DomainExceptionHandler`) when `StartsAt <= clock now`, all before the transaction, so nothing is written or released. Then the existing transaction (conditional update, seat `$inc`). The check is a pre-read rather than an abort inside the transaction because the fake runner cannot roll back, and `startsAt` never changes so the pre-read cannot race. Extend `FakeBookingRepository`, add tests (past, exactly now, future; seats, status and outbox unchanged), document the 409 in `README.md`.
   - Route `POST /bookings/{id}/cancel` with `CancelBookingRequest(string? Email)`.
   - Extend the fakes, add tests, document the route in `README.md`.
2. **api-gateway**: add the endpoint entry to `endpoints.json`: `POST /api/bookings/{id}/cancel`, timeout 5s, headers `Content-Type`, backend `booking_api`, `url_pattern /bookings/{id}/cancel`. The template already gives non-GET methods an explicit backend method.
3. **web**: `api.cancelBooking(id, email)` in `src/api.ts`; `cancelledAt?` on `Booking`; `BookingTable` takes `onCancel` and renders a `cancel-booking` button (`data-testid`) only when `status === "confirmed"`; `MyBookingsPage` calls it, disables the button while pending, reloads the overview, and shows errors with `Text tone="error"`. The Express proxy already forwards any `/api/*`, so the server is unchanged.
4. **e2e-tests**: the API test (AC-8) in `api.spec.ts` and the UI test (AC-9) in `ui.spec.ts`. Both pick an event no other spec books, so parallel specs cannot disturb the seat-count equality.

## Proof
| AC | Proof | Repo |
|---|---|---|
| AC-1 to AC-4, AC-7, AC-10 | new `BookingServiceTests` cases (`dotnet test`) | booking-api |
| AC-5 | `sh check.sh` (needs Docker) | api-gateway |
| AC-6 | `npm test` (build and server tests) for web; behaviour proven by AC-9 | web |
| AC-8, AC-9 | new Playwright tests; `npm test` (Playwright against the running compose stack, which the user keeps up) in verify | e2e-tests |

Test commands (from the hub's workspace config): booking-api `docker run --rm -v "$PWD":/src -w /src mcr.microsoft.com/dotnet/sdk:10.0 dotnet test` (the machine has only .NET SDK 8, the repo targets .NET 10; needs Docker, run from the booking-api worktree), api-gateway `sh check.sh`, web `npm test`, e2e-tests `npm test` (registered by the user's request; was `npm run typecheck`). The stack must be running with the booking-api, api-gateway and web changes deployed, so e2e-tests is verified last.

## Risks and rollback
- The unit tests use fakes, so the real Mongo `FindOneAndUpdate` inside a transaction is proven only by the e2e run; the stack should be run once before merge.
- Parallel e2e specs share seat counts. The dedicated-event choice mitigates this; if the seed has no spare event, the equality weakens to "seats back by at least quantity" and verify will say so.
- No auth: id plus email is the only check (existing hub known unknown, unchanged).
- Rollback: revert the PRs in reverse order (e2e-tests, web, api-gateway, booking-api). The only data change is `status: cancelled` and `cancelledAt` on cancelled bookings, whose seats stay released.
- After a booking-api revert, old code would read documents carrying `cancelledAt`; `BookingDocument` has no `[BsonIgnoreExtraElements]` (Documents.cs:20), so the driver would throw. Step 1 adds that attribute, but it ships in the same PR as cancel, so reverting the whole PR would remove it again. To roll back after cancels exist, remove the route (or the gateway entry) and keep the attribute, or first mark cancelled documents back. Rolling back before any cancel has happened is a plain revert.
- Merge order: booking-api, api-gateway, web, e2e-tests.

## Open questions

## Deviations
- Reopen after PR review (booking-api): adds AC-10, reversing the spec's "no time rule". Only booking-api code changes; web already shows API errors, the gateway and e2e-tests are unchanged. The e2e cancel tests use seeded future events (DatabaseInitializer.cs:29 seeds from today 20:00 UTC; if an e2e run happens after a seeded event's start, its cancel gets 409: verify will say so). No contract shape changes, only a new 409 reason.
- Build, booking-api: `dotnet test` cannot run here (local SDK 8.0.420, repo targets .NET 10, error NETSDK1045). The user registered the Docker command above as booking-api's test command. The code is written but was not compiled before this change; the first Docker run is its first build.
