# Spec — points history empty limit returns 400

## Acceptance criteria
- AC-1: `GET /points/{email}/history?limit=` returns 200 and asks the store for 100 lines (the default). Proven by an `api.test.js` case that fails before the fix (400) and passes after.
- AC-2: Other invalid limits (`0`, `-1`, `abc`, `1.5`, `501`) still give 400 and never reach the store, and valid limits behave as before. Proven by the existing AC-4 case in `api.test.js`, with `""` moved out of its rejected list (feature-001 listed it as rejected; this task reverses that on purpose).
- AC-3: `GET /points/{email}` and `GET /healthz` behave as before. Proven by the existing `api.test.js` cases, unchanged and passing.

## Behaviour
- Given a blank form field, when `GET /points/a@b.c/history?limit=`, then 200 with at most 100 entries (AC-1).
- Given `?limit=abc`, then 400 (AC-2).

## Contracts
| Contract | Change | Producers | Consumers |
|---|---|---|---|
| HTTP `GET /points/{email}/history` | `limit=` (empty) now means the default instead of 400; tolerant, additive | points-api | external clients (none in this workspace); no peer-team consumer |

No event or collection touched, so there is no graph to draw; the route's only producer is points-api (see feature-001's spec for the collection graph, unchanged).

## Open questions
- [x] None open.
