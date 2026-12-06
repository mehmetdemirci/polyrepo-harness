# Spec — Let support agents see a customer's bookings and loyalty points in one place

## Acceptance criteria
- AC-1: `GET /api/customers/{email}` on support-console returns JSON `{email, points, bookings:[{bookingId, eventId, eventTitle, quantity, bookedAt}]}` combining both sources; email is trimmed and lowercased. Proven by a server test with fake upstreams.
- AC-2: The page at `/` has an email form; submitting shows the points balance and a bookings table (event title, quantity, booked at) for that customer. Proven by a test of the rendered page/handler with fake upstreams.
- AC-3: A customer with no bookings shows an empty-state message and the points balance (0 when unknown); an email without `@` gives 400 and no upstream call. Proven by server tests.
- AC-4: If one upstream fails or times out, the other part is still returned and the failed part is flagged (`bookingsError` / `pointsError`, shown in the page); the endpoint is 200 if at least one succeeded, 502 if both failed. Proven by server tests.
- AC-5: If `GET /events/{id}` fails for a booking, that row shows `eventTitle` = `eventId` and the rest still shows. Proven by a server test.
- AC-6: Upstream base URLs come from env (`BOOKINGS_BASE_URL`, `POINTS_BASE_URL`, `PORT`) with no secrets in the repo; no write calls (only GET) are made upstream. Proven by a config test and a test that fake upstreams received only GET.
- AC-7: The README states: no authentication, internal network only. Proven by review of `README.md` in the review step.

## Behaviour
- Given a customer with 2 bookings and 120 points, when an agent submits their email, then both appear on one screen (AC-1, AC-2).
- Given the points service is down, when an agent looks up an email, then bookings show and "points unavailable" is shown (AC-4).
- Given an email with upper case or spaces, when looked up, then it is normalised before calling upstreams (AC-1).

## Contracts
No contract is changed. support-console only consumes existing routes, tolerant of extra fields:

| Contract | Change | Producers | Consumers |
|---|---|---|---|
| `GET /api/bookings?email=` (api-gateway -> booking-api `GET /bookings`) | none | ticketing:api-gateway, ticketing:booking-api | support:support-console (new), ticketing:web |
| `GET /api/events/{id}` (api-gateway -> booking-api) | none | ticketing:api-gateway, ticketing:booking-api | support:support-console (new) |
| `GET /points/{email}` | none | loyalty:points-api | support:support-console (new) |

The two teams are consumers' peers: no change is needed from them, but they should know a new consumer exists (the gateway's rate limit applies only to `POST /api/bookings`; `points-api` computes the balance per request, so lookup volume is theirs to be told about). Source: `ticketing/.../api-gateway.md:42-46`, `loyalty/.../points-api.md:38`.

## Open questions
