# Intent — Member points history

## Problem
A member can see only their points balance (`GET /points/{email}`, `points-api/src/http.js:13`), a single sum. They cannot see which booking earned what, or when.

## Outcome
A member (identified by email, as for the balance) can fetch their points history: one line per booking with its points and when they were awarded.

## Affected users and systems
- Members / external API clients (no caller of points-api inside this workspace, `system/ecosystem.md` HTTP table).
- Repo: points-api only. The `points` collection already holds one doc per booking with `_id` (bookingId), `points`, `awardedAt` (`points-worker/src/store.js:13`), so points-worker and the `booking.created` contract do not change.
- Contract touched: one new additive route `GET /points/{email}/history`; the existing `GET /points/{email}` is unchanged.

## Constraints and non-goals
- Read-only; points-api never writes points. Keeps the once-per-booking rule: one line per bookingId (guaranteed by `_id`).
- Same email normalisation and error handling (400 / 503) as the balance route.
- Non-goals: no auth (none exists in this repo), no refunds/cancellations, no event titles (would need ticketing data), no change to points-worker.

## Open questions
- [x] Order of lines: newest first.
- [x] Size: `?limit=`, default 100, max 500, so no response is unbounded.
- [x] Fields per line: `bookingId`, `eventId`, `points`, `awardedAt` (ISO 8601).
- [x] Route: `GET /points/{email}/history`.
(All four: the user took the recommendation.)
