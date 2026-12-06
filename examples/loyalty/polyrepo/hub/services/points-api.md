---
repo: points-api
analyzed_commit: b70e39f9bd3eedc64859755347f1723a8a8a7239
analyzed_at: 2026-12-05
role: Read-only HTTP API returning a customer's loyalty points balance from MongoDB
publishes:
consumes:
http: GET /healthz, GET /points/{email}
calls:
owns_data:
reads_data: points
---
<!-- Front matter lists are comma separated and must match the sections below; query.py answers cross-repo questions from them. -->

# points-api

**Role:** Returns the summed loyalty points balance for an email, read from the `points` collection written by points-worker.
**Stack:** Node.js (ESM, engines >=26, Docker node:26-alpine), plain `node:http`, mongodb driver 7.9.1 (`package.json`).

## Build, run, test
- Install: `npm ci`
- Run: `npm start` (`node src/main.js`), default port 8101
- Test: `npm test` (`node --test`); single file: `node --test test/api.test.js`
- Docker: `Dockerfile` (`npm ci --omit=dev`, runs as `node`, exposes 8101)

## Gotchas for agents
- Strictly read-only: it never writes points; the writer is points-worker per the comment in `src/store.js:3` (that repo not verified here).
- Balance is computed on every request by `$group`/`$sum` of `points` over all documents matching `email` (`src/store.js:9`); the collection is a ledger of rows, not one balance doc. No index is created here. The index on `email` is created by points-worker at startup (`points-worker/src/store.js:8`).
- Email is trimmed and lowercased (`src/points.js:1`); stored emails must be lowercase or they will not match. points-worker normalizes the same way (`points-worker/src/points.js:5`).
- Validation is only `includes("@")`; unknown emails return 200 with `points: 0`, not 404 (`src/http.js:16`, `src/store.js:10`).
- Any store error becomes 503 (`src/http.js:19`); `/healthz` does not check MongoDB.
- Startup fails if Mongo is unreachable (top-level await in `src/main.js:5`).
- `decodeURIComponent` is outside the try block, so a malformed percent-encoding may throw and crash the handler. [TBD: verify behaviour with a test]
- No auth in this repo. [TBD: whether a gateway enforces it]

## Exposes
- `GET /healthz` -> `{status:"ok"}` (`src/http.js:12`)
- `GET /points/{email}` -> `{email, points}`; 400 if no `@`, 503 if store fails (`src/http.js:13-22`)
- Any other route: 404. No events published.

## Consumes
- MongoDB (db `loyalty`, collection `points`) via `MONGO_URI` (`src/store.js`, `src/main.js`).
- No calls to other services; no queues.

## Data
- Reads: `points` (db `loyalty`; owner points-worker per `src/store.js:3`). Writes: none.

## Configuration
- `PORT` (default 8101), `MONGO_URI` (has a localhost default) (`src/main.js:4-5`). The db name `loyalty` is a default argument in `openStore` (`src/store.js:4`).

## Entry points
- `src/main.js` (startup)
- `src/http.js` (routes)
- `src/store.js` (Mongo access)
- `test/api.test.js`
