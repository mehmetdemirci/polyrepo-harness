---
repos: points-api
---
# Plan — points history empty limit returns 400

## Scope
points-api only: the `limit` parsing in `src/http.js` and its test.

`rules.md` convention "List routes are bounded" is touched. It says every list route takes `?limit=` (default 100, max 500) and "an invalid value gives 400". An empty `limit=` fits its purpose: the bound is kept, because an empty value resolves to the default 100, so no response is unbounded and the cap of 500 is unchanged. It does not fit the rule's wording, which would make `limit=` an invalid value. The plan treats an empty value as absent rather than invalid, so the rule's text is amended (done in `rules.md`, same task): an empty `?limit=` counts as absent and gets the default; any other invalid value still gives 400; the tests cover the empty value too. Other list routes in loyalty (none today) follow the same rule.

## Steps
points-api (test command: `npm test`, from `hub/polyrepo.json`):
1. In `test/api.test.js`, add a case for `?limit=` expecting 200 and the store called with 100; remove `""` from the rejected list in the AC-4 case (adjusting the call-count assertion). Run it: the new case fails (400).
2. In `src/http.js`, read the `limit` text and parse it only when it is non-empty: `url.searchParams.get("limit") !== ""` joins the `has("limit")` condition.
3. Run `npm test`.

Hub: the "List routes are bounded" text in `hub/rules.md` is amended as described under Scope.

## Proof
- AC-1: new `api.test.js` case (`?limit=` gives 200, store called with 100), failing before the fix; points-api.
- AC-2: existing AC-4 case in `api.test.js`, with `""` removed from its rejected list; points-api.
- AC-3: existing `api.test.js` balance and healthz cases, unchanged; points-api.

## Risks and rollback
Low: one condition. A client that relied on `limit=` giving 400 would now get 200 (none known). Rollback: revert the commit.

## Open questions
- [x] None open.

## Deviations
