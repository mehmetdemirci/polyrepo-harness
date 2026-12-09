# Intent — points history empty limit returns 400

Follows feature-001-member-points-history (spec: `../feature-001-member-points-history/spec.md`, AC-4).

## Problem
`GET /points/{email}/history?limit=` (the key present, the value empty, as a client form sends it when its field is left blank) returns 400 `limit must be an integer from 1 to 500`. `src/http.js` treats any present `limit` as a value to validate, and the feature-001 test lists `""` among the rejected values.

## Outcome
An empty `limit` is treated as absent: 200 with the default 100 lines. Every other invalid value (`0`, `-1`, `abc`, `1.5`, `501`) still gives 400.

## Affected users and systems
Clients of `GET /points/{email}/history` (none in this workspace). Repo: points-api only. No contract shape changes (the route accepts one more input, tolerantly).

## Constraints and non-goals
- Only the empty string is defaulted; whitespace (`limit=%20`) stays 400.
- No change to the balance route, the store, or points-worker.

## Open questions
- [x] Should `limit=` mean the default? Yes: stated in the request.
