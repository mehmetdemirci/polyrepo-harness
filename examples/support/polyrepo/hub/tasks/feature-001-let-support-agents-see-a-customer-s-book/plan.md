---
repos: support-console
---

# Plan — Let support agents see a customer's bookings and loyalty points in one place

## Scope
- New greenfield repo `support-console` (Node.js, `node:http`, `node --test`, no runtime dependencies, same style as points-api), registered planned in `hub/polyrepo.json`, with a `hub/services/support-console.md` page (`status: planned`).
- No change to ticketing or loyalty repos. Their parts: none; they are called as they are today. Courtesy dependency: tell both teams a new read-only consumer exists.
- `hub/rules.md` decisions: none touched (no contract change). [checked at plan time: rules.md has no decision on this area]
- **Auth is out of scope by decision of the user: the app has no login and must run on the internal network only.** README says so (AC-7).

## Steps
1. In `support-console`: `git init`, `package.json` (ESM, scripts `start`, `test`), `.gitignore`.
2. Failing tests first with fake upstream HTTP servers (`test/api.test.js`), covering AC-1 to AC-6.
3. `src/config.js` (env read, defaults for local ports), `src/upstream.js` (GET-only fetch with 3 s timeout), `src/customer.js` (normalise email, fetch bookings and points in parallel, resolve event titles with cache per request, partial-failure logic), `src/http.js` (`GET /api/customers/{email}`, `GET /healthz`, `GET /` page), `src/main.js`.
4. `public/index.html` + small inline script: email form, points, bookings table, error flags, empty state. HTML-escape all upstream values.
5. `README.md` (run, env vars, no-auth warning), `Dockerfile` (node alpine, port 8201).
6. Run `npm test`.

## Proof
All in `support-console`, command `npm test` (`node --test`):
- AC-1: `test/api.test.js` "combines bookings and points", "normalises email".
- AC-2: `test/page.test.js` served `/` contains the form and the script renders points and rows from the endpoint payload (render function unit-tested).
- AC-3: `test/api.test.js` "empty bookings", "unknown email 0 points", "400 without @, upstream not called".
- AC-4: `test/api.test.js` "bookings down", "points down", "both down 502".
- AC-5: `test/api.test.js` "event lookup failure falls back to id".
- AC-6: `test/config.test.js` env and defaults; fake upstream records methods, asserts only GET.
- AC-7: reviewer reads `README.md` (and `grep -i "no authentication" README.md` in verify).

## Risks and rollback
- Customer emails and purchases are exposed with no auth: mitigated only by internal-network deployment; this is a stated, accepted limit.
- Event title lookups multiply calls to booking-api (one per distinct event; capped by dedup within a request, 3 s timeout); points-api sums on every request. Low volume expected for agents; [TBD] confirm with ticketing/loyalty if heavy use is expected.
- `points-api` malformed percent-encoding may crash its handler (`points-api.md:33`); we always `encodeURIComponent` the email.
- Rollback: the repo is new and nothing else depends on it; stop and delete the deployment.

## Open questions

## Deviations
