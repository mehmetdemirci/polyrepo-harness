# Verify — Add admin-cli: support CLI listing a customer's bookings by email
<!-- polyrepo:template -->

## Acceptance criteria
<!-- One row per AC in spec.md. Met = yes only with evidence beside it: the test and its file, or a recorded run. `task.py close` checks this table. -->
| AC | Met | Evidence |
|---|---|---|
| AC-1 | yes | admin-cli/test/cli.test.js: "AC-1: calls /api/bookings with the email URL-encoded…" and "AC-1: the API url comes from ADMIN_CLI_API_URL…"; recorded `task.py run admin-cli` in the `node:26-alpine` container (10/10 pass, 0 skipped, with the stack up) |
| AC-2 | yes | admin-cli/test/cli.test.js: "AC-2: cancelled booking shows cancelledAt, confirmed shows -" and "AC-2: --json prints the response body unchanged"; same recorded run |
| AC-3 | yes | admin-cli/test/cli.test.js: "AC-3: no bookings prints a message and exits 0"; same recorded run |
| AC-4 | yes | admin-cli/test/cli.test.js: four "AC-4" tests (missing email, problem-details error, non-JSON error body, unreachable API); same recorded run |
| AC-5 | yes | admin-cli/test/stack.test.js "AC-5: a booking made and then cancelled is listed with cancelledAt" passed in `ADMIN_CLI_REQUIRE_STACK=1 ADMIN_CLI_API_URL=http://host.docker.internal:8000 task.py run admin-cli`, run in the `node:26-alpine` container (10/10 pass, 0 skipped; with `ADMIN_CLI_REQUIRE_STACK=1` the test fails instead of skipping, so a pass means it ran) against the compose stack `ticketing-verify`, which the `verify-e2e` check had just brought up (11 API + 3 UI tests pass) |

## Evidence per repo
<!-- Rows are added by `task.py run <repo>` and, for required checks, `task.py check <name>`; don't write them by hand. -->
| Repo | Command | Result (exit code / summary) |
|---|---|---|
| admin-cli | `npm test` | exit code 0 · # duration_ms 221.302083 |
| admin-cli | verify-secrets: `python3 {hub}/skills/verify-secrets/scan.py .` | exit code 0 · no secrets found in admin-cli |
| workspace | verify-e2e: `docker compose -p ticketing-verify up -d --build --wait && cd e2e-tests && npm run test:api && npm run test:ui` | exit code 0 ·   3 passed (2.7s) |
| admin-cli | `docker run --rm -v "$PWD":/app -w /app -e ADMIN_CLI_API_URL -e ADMIN_CLI_REQUIRE_STACK node:26-alpine npm test` | exit code 0 · ℹ duration_ms 250.609333 |

## Checks
<!-- Optional team extensions (verify-* skills that aren't required): what each found, and what was done about it. -->
| Check | Result | Action |
|---|---|---|

## Review
<!-- The polyrepo:reviewer verdict (a hook records it in review.json) and how each finding was handled. -->
Rounds 1 and 2: changes requested, all findings about evidence, none about code (no bugs in `src/cli.js`).
- Empty AC table (round 1): filled above.
- Node 26 never run (rounds 1 and 2): the plan was updated and re-approved; the approved test command now runs `npm test` in the `node:26-alpine` container, and every recorded run after that used it.
- AC-5 pass not visible in the recorded evidence (round 2): `test/stack.test.js` fails instead of skipping when `ADMIN_CLI_REQUIRE_STACK=1`; the recorded run with that flag and the stack up passed 10/10, 0 skipped.
- Own change: `/api/bookings` in admin-cli/src/cli.js is now the named constant `BOOKINGS_PATH` (rule `no-magic-strings`; the gateway declares the same route in api-gateway/config/settings/shared/endpoints.json).
Round 3: approve, no findings. The reviewer noted that `evidence.json` records only a duration line, so the "10/10, 0 skipped" detail here comes from the run output, not from `evidence.json`; it did not treat that as a finding.
