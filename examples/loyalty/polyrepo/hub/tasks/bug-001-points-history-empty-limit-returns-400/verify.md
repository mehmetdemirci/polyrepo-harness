# Verify — points history empty limit returns 400
<!-- polyrepo:template -->

## Acceptance criteria
<!-- One row per AC in spec.md. Met = yes only with evidence beside it: the test and its file, or a recorded run. `task.py close` checks this table. -->
| AC | Met | Evidence |
|---|---|---|
| AC-1 | yes | `points-api/test/api.test.js` "an empty ?limit= ... default 100": failed with 400 before the fix, passes after; recorded `npm test` run |
| AC-2 | yes | `points-api/test/api.test.js` AC-4 case, `""` removed from the rejected list: 400 for 0, -1, abc, 1.5, 501; rejected requests never reach the store |
| AC-3 | yes | existing balance, healthz and 503 cases in `api.test.js`, unchanged and passing |

## Evidence per repo
<!-- Rows are added by `task.py run <repo>` and, for required checks, `task.py check <name>`; don't write them by hand. -->
| Repo | Command | Result (exit code / summary) |
|---|---|---|
| points-api | `npm test` | exit code 0 · tests 8 · pass 8 · fail 0 · cancelled 0 · skipped 0 · todo 0 |
| points-api | verify-secrets: `python3 {hub}/skills/verify-secrets/scan.py .` | exit code 0 · no secrets found in points-api |

## Checks
<!-- Optional team extensions (verify-* skills that aren't required): what each found, and what was done about it. -->
| Check | Result | Action |
|---|---|---|

## Review
Reviewer verdict: approve, no findings. Its one note: the code condition (`get("limit")` truthy) differs in form from plan step 2 but behaves the same; no change needed. It did not run the tests itself; the recorded `npm test` run is above.
