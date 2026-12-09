---
repos: points-api
---
# Plan — Member points history

## Scope
- points-api only: a new read route and a new store query. points-worker is not touched (the collection already holds everything needed). No consumer to make tolerant: the route is additive.
- `rules.md` has no numbered Decisions. The convention "Points once per booking" (extension once-per-booking) applies: this change is read-only and awards nothing; one line per booking follows from `_id = bookingId`, which AC-5 checks. No redelivery test is needed because nothing here awards, refunds or adjusts points.

## Steps
points-api (test command `npm test`, from `hub/polyrepo.json`), in `.worktrees/<id>/points-api`:
1. Tests first in `test/api.test.js`: history route cases for AC-1 to AC-5 (they fail before the code).
2. `src/store.js`: add `history(email, limit)`: `points.find({ email }).sort({ awardedAt: -1, _id: 1 }).limit(limit)`, mapping `_id` to `bookingId`, `awardedAt` to ISO string.
3. `src/http.js`: route `^/points/([^/]+)/history$`; reuse the decode/normalise/validation path of the balance route (extract a small helper rather than copying it); parse `limit`; 400 / 503 as in AC-3, AC-4. Update the header comment.
4. `README.md` of points-api: document the route.

## Proof
- AC-1: `test/api.test.js` history shape case (points-api, `npm test`).
- AC-2: `test/api.test.js` ordering case, and the sort asserted on the store call.
- AC-3: `test/api.test.js` normalisation, 400, 503 and empty cases.
- AC-4: `test/api.test.js` limit default, cap and invalid-value cases.
- AC-5: `test/api.test.js` stub serving balance and history from the same rows; sum equals balance, no repeated bookingId.
- AC-6: existing `api.test.js` cases pass unchanged.
- Not covered by unit tests: the real Mongo sort and index use (`awardedAt` is not indexed; the `email` index narrows the scan). Risk accepted for now (see below); a manual check against a local Mongo is suggested at verify.

## Risks and rollback
- A member with very many bookings: the `limit` bounds the response; the sort runs in memory on that member's rows only (the `email` index narrows them). Adding an `{email, awardedAt}` index would be points-worker's job (it creates indexes), left out of scope.
- Rollback: revert the points-api PR; the route is additive and nothing else depends on it. Merge order: not applicable (one repo).

## Open questions
- [x] intent.md questions answered: recommendations taken.

## Deviations
