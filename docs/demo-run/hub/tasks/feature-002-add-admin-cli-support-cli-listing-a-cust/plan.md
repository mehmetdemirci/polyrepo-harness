---
repos: admin-cli
---
# Plan — Add admin-cli: support CLI listing a customer's bookings by email

## Scope
Only the new greenfield repo `admin-cli` (registered as planned; built in place with `git init`). No change to booking-api, api-gateway or web: the route already exists.

## Steps
1. `package.json` (`bin: admin-cli`, `"type": "module"`, `engines.node: ">=26"`, `npm test` = `node --test`), no runtime dependencies.
2. `src/cli.js`: parse args (`bookings <email>`, `--api-url`, `--json`, `ADMIN_CLI_API_URL`, default `http://localhost:8000`), call the route with `fetch`, format output, map errors to exit codes.
3. `test/cli.test.js` with a stub HTTP server for AC-1 to AC-4; `test/stack.test.js` for AC-5, skipped unless `ADMIN_CLI_API_URL` is set, and failing instead of skipping when `ADMIN_CLI_REQUIRE_STACK=1` (so a passing recorded run proves it ran).
4. `README.md` with usage; `.gitignore`; `git init` and a first commit.

## Proof
- Test command for admin-cli (approved, run by `task.py run admin-cli`): `docker run --rm -v "$PWD":/app -w /app -e ADMIN_CLI_API_URL -e ADMIN_CLI_REQUIRE_STACK node:26-alpine npm test`, so the tests run on Node 26 whatever Node the machine has.
- AC-1 to AC-4: that command, unit tests with a stub server.
- AC-5: `test/stack.test.js` against the compose stack, run during `/polyrepo:verify` with the stack up: `ADMIN_CLI_REQUIRE_STACK=1 ADMIN_CLI_API_URL=http://host.docker.internal:8000 task.py run admin-cli`; a pass means the stack test ran (it fails, not skips). It books and cancels through the gateway, then runs the CLI.

## Risks and rollback
- AC-5 and the `verify-e2e` check both need Docker; without it AC-5 cannot be proven.
- This machine has Node v20 but the repo requires >=26, so the approved test command runs `npm test` inside the `node:26-alpine` image (needs Docker; the image is already used by the compose build of `web`).
- Rollback: delete the repo and `hub/services/admin-cli.md`; nothing else depends on it.

## Open questions
- [x] Answered in intent.md.

## Deviations
- Review round 1 and 2 (changes requested): (1) the test command changed from `npm test` on the host (Node v20, never on Node 26) to the `node:26-alpine` container command in Proof; (2) `test/stack.test.js` fails instead of skipping when `ADMIN_CLI_REQUIRE_STACK=1`, so the recorded AC-5 run shows it ran. (3) Own change: `/api/bookings` in `src/cli.js` is now the constant `BOOKINGS_PATH` (rule `no-magic-strings`).
