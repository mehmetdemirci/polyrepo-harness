# Verify — add .nvmrc pinning Node 26 to points-api and points-worker
<!-- polyrepo:template -->

## Acceptance criteria
<!-- One row per AC in spec.md. Met = yes only with evidence beside it: the test and its file, or a recorded run. `task.py close` checks this table. -->
| AC | Met | Evidence |
|---|---|---|
| AC-1 | yes | `polyrepo/points-api/.nvmrc` contains `26` (matches `engines.node` >=26 and `FROM node:26-alpine`); recorded `npm test` run, 8/8 pass |
| AC-2 | yes | `polyrepo/points-worker/.nvmrc` contains `26` (matches `engines.node` >=26 and `FROM node:26-alpine`); recorded `npm test` run, 3/3 pass |

## Evidence per repo
<!-- Rows are added by `task.py run <repo>` and, for required checks, `task.py check <name>`; don't write them by hand. -->
| Repo | Command | Result (exit code / summary) |
|---|---|---|
| points-api | `npm test` | exit code 0 · tests 8 · pass 8 · fail 0 · cancelled 0 · skipped 0 · todo 0 |
| points-worker | `npm test` | exit code 0 · tests 3 · pass 3 · fail 0 · cancelled 0 · skipped 0 · todo 0 |
| points-api | verify-secrets: `python3 {hub}/skills/verify-secrets/scan.py .` | exit code 0 · no secrets found in points-api |
| points-worker | verify-secrets: `python3 {hub}/skills/verify-secrets/scan.py .` | exit code 0 · no secrets found in points-worker |

## Checks
<!-- Optional team extensions (verify-* skills that aren't required): what each found, and what was done about it. -->
| Check | Result | Action |
|---|---|---|

## Review
<!-- The polyrepo:reviewer verdict (a hook records it in review.json) and how each finding was handled. -->
Verdict: approve. No findings. (The reviewer did not read `rules.md` or the service pages; the change touches no contract or decision.)
