# Spec — Member points history

## Acceptance criteria
(Open questions answered: the user took all four recommendations.)
- AC-1: `GET /points/{email}/history` returns `{email, history: [...]}` with one entry per booking, each `{bookingId, eventId, points, awardedAt}`, `awardedAt` as an ISO 8601 string. Proven by an `api.test.js` case with a stub store.
- AC-2: Entries are ordered newest first by `awardedAt`. Proven by an `api.test.js` case where the stub returns rows out of order, plus a store-level query test of the sort (the store passes `sort {awardedAt: -1}`).
- AC-3: The email is trimmed and lowercased as for the balance; a malformed escape or an email without `@` gives 400; a store failure gives 503; an unknown member gives 200 with `history: []`. Proven by `api.test.js`.
- AC-4: `?limit=` caps the entries (default 100, max 500; a non-integer or < 1 gives 400). Proven by `api.test.js`.
- AC-5: One line per booking: a booking never appears twice, and the sum of the history's points equals the balance for the same member (while within the limit). Proven by `api.test.js` with a stub store that serves both from the same rows.
- AC-6: `GET /points/{email}` and `GET /healthz` behave as before. Proven by the existing `api.test.js` cases, unchanged and passing.

## Behaviour
- Given a member with bookings B1 (10 points, Monday) and B2 (20 points, Tuesday), when `GET /points/Ada@Example.com/history`, then 200 with B2 first, then B1 (AC-1, AC-2, AC-3).
- Given a member with no bookings, then 200 and `history: []` (AC-3).
- Given the store is down, then 503 (AC-3).

## Contracts
| Contract | Change | Producers | Consumers |
|---|---|---|---|
| HTTP `GET /points/{email}/history` | new, additive | points-api | external clients (none in this workspace); no peer-team consumer |
| `points` collection | none (read only; uses existing fields `email`, `points`, `eventId`, `awardedAt`, `_id`) | points-worker | points-api |

`query.py graph points` (the route graph does not draw routes; `query.py route` finds no match yet because the route is new):
```mermaid
flowchart LR
  r_points_api["points-api"]
  d_points[("points")]
  r_points_worker["points-worker"]
  e_booking_created{{"booking.created"}}
  d_points -.->|reads| r_points_api
  e_booking_created -->|consumes| r_points_worker
  r_points_worker ---|owns| d_points
```
Nothing downstream of the collection changes; points-worker is untouched.

## Open questions
- [x] The four questions in intent.md: answered, recommendations taken.
