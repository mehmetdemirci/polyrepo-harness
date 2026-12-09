---
repo: points-api
analyzed_commit: 05df33e600a09d2ac958dfbe454b3e4c388a19fd
analyzed_at: 2026-12-09
role: Read-only HTTP API returning a customer's loyalty points balance and booking history from MongoDB
publishes:
consumes:
http: GET /healthz, GET /points/{email}, GET /points/{email}/history
calls:
owns_data:
reads_data: points
---
<!-- Front matter lists are comma separated and must match the sections below; query.py answers cross-repo questions from them. -->

# points-api

**Role:** Returns the summed loyalty points balance and the per-booking history for an email, read from the `points` collection written by points-worker.
**Stack:** Node.js (ESM, engines >=26, Docker node:26-alpine), plain `node:http`, mongodb driver 7.9.1 (`package.json`).

## Build, run, test
- Install: `npm ci`
- Run: `npm start` (`node src/main.js`), default port 8101 (`src/main.js:4`)
- Test: `npm test` (`node --test`); single file: `node --test test/api.test.js`
- Docker: `Dockerfile` (`npm ci --omit=dev`, runs as `node`, exposes 8101)

## Gotchas for agents
- Strictly read-only: it never writes points; the writer is points-worker per the comment in `src/store.js:3`; it inserts one row per booking (`points-worker/src/store.js:13`).
- Balance is computed on every request by `$group`/`$sum` of `points` over all documents matching `email` (`src/store.js:14`); the collection is a ledger of rows, not one balance doc. No index is created here; points-worker creates the `email` index at startup (`points-worker/src/store.js:8`).
- Email is trimmed and lowercased (`src/points.js:1-2`, used at `src/http.js:25`); stored emails must be lowercase or they will not match; points-worker normalizes the same way (`points-worker/src/points.js:4-6`).
- Validation is only `includes("@")`; unknown emails return 200 with `points: 0` (or `history: []`), not 404 (`src/http.js:26`, `src/store.js:15`).
- Any store error becomes 503 (`src/http.js:37-38`); `/healthz` does not check MongoDB (`src/http.js:16`).
- Startup fails if Mongo is unreachable (top-level await in `src/main.js:5`).
- Malformed percent-encoding in the email returns 400 `malformed email` (`src/http.js:20-24`).
- History `limit`: default 100, max 500; must match `^\d+$` and be 1..500, else 400 (`src/http.js:4-5`, `src/http.js:27-32`). An empty `?limit=` counts as absent and gets the default 100, not 400 (`src/http.js:28-29`; `test/api.test.js` bug-001). `limit` is only read on the `/history` route; it is ignored on `/points/{email}`.
- History is sorted `awardedAt` desc, then `_id` asc as tiebreak; `bookingId` is the row `_id` (`src/store.js:17-19`). `awardedAt` is emitted as an ISO string (`src/http.js:36`).
- No auth in this repo. [TBD: whether a gateway enforces it]
- Test Mongo queries without MongoDB: `src/store.js:11` exposes `createStore(collection)`; `test/store.test.js` passes it a fake collection and asserts the filter and sort it was given. The fake does its own sorting, so assert the arguments, not only the result order. · source: feature-001-member-points-history (Lesson-003)
- `package.json` requires Node `>=26` (`engines`), but `npm ci` and `npm test` also run on Node 20 with only an EBADENGINE warning, so a green run on Node 20 is not proof for the target runtime; check `node --version` first. · source: feature-001-member-points-history, chore-001-add-nvmrc-pinning-node-26-to-points-api- (Lesson-002)

## Exposes
- `GET /healthz` -> `{status:"ok"}` (`src/http.js:16`)
- `GET /points/{email}` -> `{email, points}`; 400 if malformed encoding or no `@`, 503 if store fails (`src/http.js:17-34`)
- `GET /points/{email}/history?limit=` -> `{email, history:[{bookingId, eventId, points, awardedAt}]}` newest first; 400 on bad email or non-empty bad limit (empty `limit=` uses the default), 503 if store fails (`src/http.js:8`, `src/http.js:35-36`)
- Any other route: 404 (`src/http.js:41`). No events published.

## Consumes
- MongoDB (db `loyalty`, collection `points`) via `MONGO_URI` (`src/store.js:4-6`, `src/main.js:5`).
- No calls to other services; no queues.

## Data
- Reads: `points` (db `loyalty`; writer points-worker per `src/store.js:3`). Writes: none.

## Configuration
- `PORT` (default 8101), `MONGO_URI` (has a localhost default) (`src/main.js:4-5`). The db name `loyalty` is a default argument in `openStore` (`src/store.js:4`).

## Entry points
- `src/main.js` (startup)
- `src/http.js` (routes)
- `src/store.js` (Mongo access, `openStore` and `createStore`)
- `test/api.test.js`, `test/store.test.js`
