# Verify — Let customers cancel a booking and release the seats

## Acceptance criteria
<!-- One row per AC in spec.md. Met = yes only with evidence beside it: the test and its file, or a recorded run. `task.py close` checks this table. -->
| AC | Met | Evidence |
|---|---|---|
| AC-1 | yes | booking-api `BookingServiceTests.Cancel_marks_booking_cancelled_and_releases_seats_in_one_transaction` (status `cancelled`, `cancelledAt`, booking kept); booking-api run 45/45; e2e `api.spec.ts` cancel test checks 200 body and the booking still listed as cancelled |
| AC-2 | yes | same unit test (seats 3 → 5, one transaction call); e2e `api.spec.ts` cancel test: seats back to the pre-booking count against the real Mongo |
| AC-3 | yes | `Cancel_twice_releases_seats_once` (409 exception, seats unchanged); e2e second cancel returns 409 and seats unchanged; the repository update is conditional on `status == confirmed` (`Repositories.cs`) |
| AC-4 | yes | `Cancel_unknown_booking_or_other_email_is_not_found_and_changes_nothing`, `Cancel_without_email_is_rejected_before_any_transaction`; e2e wrong email 404, missing email 400 |
| AC-5 | yes | api-gateway `sh check.sh` exit 0 (dev and docker render and validate); e2e cancel calls pass through the gateway on :8000; `service.json` CORS untouched |
| AC-6 | yes | web `npm test` 16/16 and `tsc --noEmit` clean; behaviour proven by AC-9 against the stack built from the worktree. Not covered: the error message path (button disabled while pending, API error shown) has no automated test |
| AC-7 | yes | `Cancel_publishes_nothing_to_the_outbox`; `git status` shows no change in notification-service or event-publisher |
| AC-8 | yes | `e2e-tests/tests/api.spec.ts` "cancels a booking and the seats come back…", run 17/17 against the compose stack built from the worktrees |
| AC-9 | yes | `e2e-tests/tests/ui.spec.ts` "cancel a booking in the UI…", same run |
| AC-10 | yes | booking-api `Cancel_after_event_started_is_refused_and_changes_nothing` (past and exactly now: `EventStartedException`, seats 3, booking `confirmed`, no `CancelledAt`, outbox unchanged), `Cancel_just_before_event_starts_still_works`, `Cancel_on_started_event_with_wrong_email_is_still_not_found`; run 49/49. The 409 HTTP mapping in `DomainExceptionHandler` has no e2e test (seed events are in the future) |

## Evidence per repo
<!-- Rows are added by `task.py run <repo>` and, for required checks, `task.py check <name>`; don't write them by hand. -->
| Repo | Command | Result (exit code / summary) |
|---|---|---|
| booking-api | `docker run --rm -v "$PWD":/src -w /src mcr.microsoft.com/dotnet/sdk:10.0 dotnet test` | exit code 0 · Passed!  - Failed:     0, Passed:    49, Skipped:     0, Total:    49, Duration: 59 ms - BookingApi.Tests.dll (net10.0) |
| api-gateway | `sh check.sh` | exit code 0 · Syntax OK! |
| web | `npm test` | exit code 0 · # duration_ms 337.645125 |
| e2e-tests | `npm test` | exit code 0 ·   17 passed (6.5s) |

## Checks
<!-- Optional team extensions (verify-* skills that aren't required): what each found, and what was done about it. -->
| Check | Result | Action |
|---|---|---|

## Review
<!-- The polyrepo:reviewer verdict (a hook records it in review.json) and how each finding was handled. -->
Verdict: approve (second review, after the PR-review change for AC-10). It checked the order of checks (400, 404, event 404, 409 started, 409 already cancelled) before the transaction, the 409 mapping, the AC-10 tests (past, exactly now, 1 ms before, wrong email), the conditional update that releases seats once, no outbox write, and that evidence postdates the reopen. Two minor notes, not fixed because any edit voids the runs and review:
- `booking-api/src/BookingApi.Api/Endpoints.cs:22` route comment lists only "409 already cancelled" (the README is right). Left as is; can go in with the next change to that file.
- No HTTP-level test for the started-event 409 (stated in the AC-10 row). Known gap, as is the web error path in AC-6.
