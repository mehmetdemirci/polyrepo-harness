# Verify — The book page says "1 seats left" when one seat is left

## Acceptance criteria
<!-- One row per AC in spec.md. Met = yes only with evidence beside it: the test and its file, or a recorded run. `task.py close` checks this table. -->
| AC | Met | Evidence |
|---|---|---|
| AC-1 | yes | `web/src/seats.test.ts` "one seat is singular": failed before the fix (`seats.ts` absent, tsc TS6053), passes now in `npm test` (recorded run, exit 0) |
| AC-2 | yes | `web/src/seats.test.ts` "other counts are plural" (0, 2, 10), same recorded `npm test` run |
| AC-3 | yes | `e2e-tests/tests/ui.spec.ts:70` "book page says '1 seat left' (singular) when one seat remains". Red before the fix: with BookPage temporarily reverted it got past the setup (event at exactly 1 seat) and failed at the "1 seat left" assertion (ui.spec.ts:94). Green after: in the required `verify-e2e` run on a fresh stack (3 UI tests passed, booking path) and in e2e-tests `npm test` (18 passed, already-drained rerun path). `BookPage.tsx` uses `formatSeatsLeft`; `npm run build` in the web image build type-checks it |

## Evidence per repo
<!-- Rows are added by `task.py run <repo>` and, for required checks, `task.py check <name>`; don't write them by hand. -->
| Repo | Command | Result (exit code / summary) |
|---|---|---|
| web | `npm test` | exit code 0 · # duration_ms 299.0005 |
| web | verify-secrets: `python3 {hub}/skills/verify-secrets/scan.py .` | exit code 0 · no secrets found in web |
| workspace | verify-e2e: `docker compose -p ticketing-verify up -d --build --wait && cd e2e-tests && npm run test:api && npm run test:ui` | exit code 0 ·   3 passed (2.7s) |
| e2e-tests | verify-secrets: `python3 {hub}/skills/verify-secrets/scan.py .` | exit code 0 · no secrets found in e2e-tests |
| e2e-tests | `npm test` | exit code 0 ·   18 passed (6.2s) |

## Checks
<!-- Optional team extensions (verify-* skills that aren't required): what each found, and what was done about it. -->
| Check | Result | Action |
|---|---|---|

## Review
<!-- The polyrepo:reviewer verdict (a hook records it in review.json) and how each finding was handled. -->
Revision 2 (web and e2e-tests): verdict approve, no findings. The reviewer did not re-run the red-before-fix run; it is recorded in the AC-3 row.
