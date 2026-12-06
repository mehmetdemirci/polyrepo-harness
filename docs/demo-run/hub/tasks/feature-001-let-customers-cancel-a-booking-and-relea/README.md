---
id: feature-001-let-customers-cancel-a-booking-and-relea
title: Let customers cancel a booking and release the seats
type: feature
owner: polyrepo demo
created_at: 2026-12-04
closed_at: 2026-12-04
merged_at: 2026-12-04
---
# Let customers cancel a booking and release the seats

Next step: none: merged 2026-12-04.

Where this task is: `task.py status`.

## Release
One PR per repo, all from branch `polyrepo/feature-001-let-customers-cancel-a-booking-and-relea`. Each PR text links the task folder `hub/tasks/feature-001-let-customers-cancel-a-booking-and-relea/` (intent.md, spec.md, plan.md, verify.md with the evidence, review.json) and the other three PRs of the set (links added once they are open).

**Merge order** (additive, nothing calls the new route until web does): 1. booking-api, 2. api-gateway, 3. web, 4. e2e-tests. e2e-tests needs the first three deployed.

**Rollback:** revert in reverse order. Once cancels exist, don't revert booking-api as a whole: it would remove `[BsonIgnoreExtraElements]` and old code would fail reading documents that carry `cancelledAt`. Remove the gateway route instead (cancelled bookings keep their released seats).

| Repo | Commit message | PR title and text |
|---|---|---|
| booking-api | `Add POST /bookings/{id}/cancel: cancel a booking and release its seats` | **Cancel a booking and release the seats.** New route taking `{email}`: 200 with the booking as `cancelled` plus `cancelledAt`; 400 missing email; 404 unknown id or another email's booking; 409 already cancelled; 409 once the event has started (`startsAt` <= now, checked before any write, so nothing is changed or released; added after PR review). The status change is a conditional update on `confirmed`, and the seat `$inc` runs in the same transaction, so seats are released exactly once. No outbox message. `BookingDocument` ignores extra elements (rollback safety). Tests: 49/49 (`dotnet test` in Docker, .NET 10). Merge first. |
| api-gateway | `Expose POST /api/bookings/{id}/cancel` | **Route for booking cancellation.** One entry in `endpoints.json`, POST (no CORS change), forwards `Content-Type`, 5s timeout. `sh check.sh` passes. Merge after booking-api. |
| web | `Add a Cancel button to the bookings list` | **Cancel from My bookings.** `api.cancelBooking`, `cancelledAt?` on `Booking`, a Cancel button on confirmed rows (disabled while pending), overview reload, errors shown. `npm test` 16/16, SPA type-checks. The error path has no automated test. Merge after api-gateway. |
| e2e-tests | `Add cancel booking e2e tests` | **E2E for cancellation.** API test: book 2, wrong email 404, cancel 200, seats back, second cancel 409, missing email 400. UI test: cancel from My bookings, row shows `cancelled`, no button. 17/17 against the stack built from these branches. Merge last. |

## Notes
<!-- Dead ends, decisions made on the way, corrections from the user (each becomes `learn.py add`). Links: ticket, PRs. -->
