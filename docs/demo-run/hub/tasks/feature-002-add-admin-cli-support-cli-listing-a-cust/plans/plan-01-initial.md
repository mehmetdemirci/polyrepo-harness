---
repos: admin-cli
---
# Plan — Add admin-cli: support CLI listing a customer's bookings by email

## Scope
Only the new greenfield repo `admin-cli` (registered as planned; built in place with `git init`). No change to booking-api, api-gateway or web: the route already exists.

## Steps
1. `package.json` (`bin: admin-cli`, `"type": "module"`, `engines.node: ">=26"`, `npm test` = `node --test`), no runtime dependencies.
2. `src/cli.js`: parse args (`bookings <email>`, `--api-url`, `--json`, `ADMIN_CLI_API_URL`, default `http://localhost:8000`), call the route with `fetch`, format output, map errors to exit codes.
3. `test/cli.test.js` with a stub HTTP server for AC-1 to AC-4; `test/stack.test.js` for AC-5, skipped unless `ADMIN_CLI_API_URL` is set.
4. `README.md` with usage; `.gitignore`; `git init` and a first commit.

## Proof
- AC-1 to AC-4: `npm test` in admin-cli (unit tests with a stub server).
- AC-5: `test/stack.test.js` against the compose stack, run during `/polyrepo:verify`; it books and cancels through the gateway, then runs the CLI.

## Risks and rollback
- AC-5 and the `verify-e2e` check both need Docker; without it AC-5 cannot be proven.
- This machine has Node v20 but the repo requires >=26, so `npm test` must run on Node 26 (e.g. via nvm or a `node:26` container); I'll check before building.
- Rollback: delete the repo and `hub/services/admin-cli.md`; nothing else depends on it.

## Open questions
- [x] Answered in intent.md.

## Deviations
