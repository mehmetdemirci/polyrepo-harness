# Verify — Member points history
<!-- polyrepo:template -->

## Acceptance criteria
<!-- One row per AC in spec.md. Met = yes only with evidence beside it: the test and its file, or a recorded run. `task.py close` checks this table. -->
| AC | Met | Evidence |
|---|---|---|
| AC-1 | yes | `points-api/test/api.test.js` "history: one entry per booking with ISO awardedAt…"; `test/store.test.js` field mapping; recorded run `npm test` exit 0 |
| AC-2 | yes | `points-api/test/store.test.js` asserts sort `{awardedAt: -1, _id: 1}` and newest-first order; `api.test.js` keeps the store's order. Proof moved from the API test to the store test: see plan.md › Deviations |
| AC-3 | yes | `points-api/test/api.test.js` "history: email is normalised; bad input is 400; down store is 503; unknown member is empty" |
| AC-4 | yes | `points-api/test/api.test.js` "history: ?limit= defaults to 100, caps at 500, rejects invalid values" (0, -1, abc, 1.5, 501, empty give 400; rejected requests never reach the store) |
| AC-5 | yes | `points-api/test/api.test.js` "history: no booking twice, and the points add up to the balance" |
| AC-6 | yes | the two original `api.test.js` cases (balance route, 503, `/healthz`, 404) unchanged and passing in the recorded `npm test` run |

## Evidence per repo
<!-- Rows are added by `task.py run <repo>` and, for required checks, `task.py check <name>`; don't write them by hand. -->
| Repo | Command | Result (exit code / summary) |
|---|---|---|
| points-api | `npm test` | exit code 0 · tests 7 · pass 7 · fail 0 · cancelled 0 · skipped 0 · todo 0 |
| points-api | verify-secrets: `python3 {hub}/skills/verify-secrets/scan.py .` | exit code 0 · no secrets found in points-api |

## Checks
<!-- Optional team extensions (verify-* skills that aren't required): what each found, and what was done about it. -->
| Check | Result | Action |
|---|---|---|

## Review
Verdict: **approve** (polyrepo:reviewer, recorded in review.json). No blocking findings.
- The fake collection in `test/store.test.js` sorts on its own, so its order assertion is weak; the assertion that carries AC-2 is `seen.sort` equal to `{awardedAt: -1, _id: 1}`, and it is there. Left as is. The real Mongo sort is still not exercised (see plan.md › Proof, manual check suggested).
- `src/http.js:36`: `toISOString()` throws, giving 503, for a stored row with a missing or invalid `awardedAt`. points-worker always writes it, so left as is.
- The reviewer did not open `README.md` (plan step 4) and did not run the tests itself; the recorded `npm test` run is the evidence.
