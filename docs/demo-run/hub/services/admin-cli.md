---
repo: admin-cli
analyzed_commit: 269b7070faa9f151b21a41405b6c095cd215af14
analyzed_at: 2026-12-04
role: Read-only support CLI that lists a customer's bookings by email, including cancelledAt, through the API gateway
publishes:
consumes:
http:
calls: api-gateway
owns_data:
reads_data:
---
<!-- Front matter lists are comma separated and must match the sections below; query.py answers cross-repo questions from them. -->

# admin-cli

**Role:** `admin-cli bookings <email>` calls `GET /api/bookings?email=` on the gateway and prints a table (or raw JSON), with `cancelledAt` for cancelled bookings. Exposes nothing (`src/cli.js:3,62`).
**Stack:** Node >=26, ES modules, zero dependencies, `node:test` (`package.json`).

## Build, run, test
- Install: nothing to install (no dependencies).
- Run: `node bin/admin-cli.js bookings <email> [--api-url <url>] [--json]` (`README.md:6-7`, `src/cli.js:4`).
- Test: `npm test` (`node --test`, `package.json:10`). Single test: `node --test --test-name-pattern=<name> test/cli.test.js`.
- Stack test: `test/stack.test.js` is skipped unless `ADMIN_CLI_API_URL` is set; with `ADMIN_CLI_REQUIRE_STACK=1` it fails instead of skipping (`test/stack.test.js:3,14`). It needs the compose stack up.
- No Dockerfile or CI file in the repo. [TBD: where CI runs the tests; the earlier plan said CI runs Node 26 like web.]

## Gotchas for agents
- Exit codes: 0 ok (also when there are no bookings), 1 request or network error, 2 bad usage (`src/cli.js:53-60,67-72`, `README.md:12`).
- Default API URL is `http://localhost:8000`; `ADMIN_CLI_API_URL` overrides it, `--api-url` wins over both (`src/cli.js:1,7`). Trailing slashes are stripped (`src/cli.js:62`).
- The email is sent as given, only URL-encoded; no trim or lower-casing (unlike web's overview) (`src/cli.js:62`).
- No auth header is sent (`src/cli.js:65`). [TBD: whether the gateway route requires auth; see `api-gateway/config/settings/shared/endpoints.json`.]
- Table columns read `id`, `eventId`, `quantity`, `status`, `cancelledAt`; missing fields print `-`. Response order is kept (`src/cli.js:22-33`). These field names are a contract with the booking service via the gateway.
- `--json` prints the body unchanged and does not validate it, so a non-list 200 body still exits 0; only the table mode checks it is a JSON array (`src/cli.js:75-90`).
- Errors read RFC 7807 `detail` or `title` from the body; non-JSON bodies give just `HTTP <status>` (`src/cli.js:36-45`).
- The AC-5 stack test creates then cancels a booking on a future event through `/api/bookings` and `/api/bookings/{id}/cancel`, so it writes data in the stack (`test/stack.test.js:17-30`).

## Exposes
- CLI command `admin-cli bookings <email>` (`bin` in `package.json:7`). No HTTP, no events published.

## Consumes
- api-gateway over HTTP: `GET /api/bookings?email=` (`src/cli.js:3,62`). The route is declared in `api-gateway/config/settings/shared/endpoints.json` per the code comment (`src/cli.js:2`), not verified from this repo.
- The stack test also calls `GET /api/events`, `POST /api/bookings`, `POST /api/bookings/{id}/cancel` (`test/stack.test.js:17-27`).
- No broker or database.

## Data
None owned or read. The CLI holds no state.

## Configuration
- Env: `ADMIN_CLI_API_URL` (`src/cli.js:7`). Test-only: `ADMIN_CLI_REQUIRE_STACK`.
- Flags: `--api-url`, `--json` (`src/cli.js:6-20`).

## Entry points
- `bin/admin-cli.js` (process main, wires stdout/stderr and exit code)
- `src/cli.js` (`parseArgs`, `formatTable`, `run`)
- `test/cli.test.js` (unit tests against a local fake server), `test/stack.test.js`
