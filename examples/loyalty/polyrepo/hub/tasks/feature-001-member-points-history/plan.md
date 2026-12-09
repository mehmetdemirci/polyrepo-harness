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
2. `src/store.js`: split out `createStore(collection)` (`openStore` builds on it, so queries are testable without Mongo) and add `history(email, limit)`: `points.find({ email }).sort({ awardedAt: -1, _id: 1 }).limit(limit)`, mapping `_id` to `bookingId`, `awardedAt` to ISO string.
3. `src/http.js`: route `^/points/([^/]+)/history$`; reuse the decode/normalise/validation path of the balance route (extract a small helper rather than copying it); parse `limit`; 400 / 503 as in AC-3, AC-4. Update the header comment.
4. `README.md` of points-api: document the route.

## Proof
- AC-1: `test/api.test.js` history shape case (points-api, `npm test`).
- AC-2: `test/store.test.js`: a fake collection, asserting the sort `{awardedAt: -1, _id: 1}` and the resulting newest-first order; `test/api.test.js` checks that the route keeps the order the store gives (see Deviations).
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
- **AC-2 proof moved from the API test to a store test.** The plan proved newest-first with an `api.test.js` case where the stub store returns rows out of order. The sort is done by the store query (`sort {awardedAt: -1, _id: 1}`) and the route passes the order through, so an out-of-order stub would only test a re-sort the route does not do. Re-sorting in the route would duplicate the store's job. So AC-2 is proven in a new `test/store.test.js` (fake collection, asserts the sort and the order), and `api.test.js` only checks that the route keeps the store's order. Reason for the split: `createStore(collection)` makes the query testable without MongoDB. The spec's AC-2 proof wording ("an `api.test.js` case where the stub returns rows out of order, plus a store-level query test") should be read accordingly; the outcome of AC-2 is unchanged.
- The decode/normalise/validation of the balance route is shared by branching one route regex (`^/points/([^/]+)(/history)?$`) in `src/http.js`, not by a separate helper function.
