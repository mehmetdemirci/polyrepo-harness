# Intent — Let support agents see a customer's bookings and loyalty points in one place

## Problem
Support agents answering a customer must look in two systems: bookings (ticketing team) and loyalty points (loyalty team). Neither is keyed for support use and there is no single view.

## Outcome
A support agent enters a customer's email and sees, on one screen, that customer's bookings and loyalty points balance. If one source is down, the other still shows and the failure is labelled.

## Affected users and systems
- Users: support agents.
- This workspace (support) has no repos yet; the view needs a new repo (greenfield).
- Peer (ticketing team): `booking-api` `GET /bookings?email=` (hub `ticketing/polyrepo/hub/services/booking-api.md:39`), reachable publicly as `GET /api/bookings?email=` via `api-gateway` (`api-gateway.md:45`). Returns bookings only: `bookingId, eventId, email, quantity, bookedAt`.
- Peer (loyalty team): `points-api` `GET /points/{email}` -> `{email, points}` (`points-api.md:38`). Unknown email returns 200 with 0; no auth in that repo, gateway unknown (`points-api.md:34`).
- Both are keyed by email, lowercased/trimmed.

## Constraints and non-goals
- Read-only: no changes to ticketing or loyalty repos; their only part is being called as they are today (no contract change).
- Non-goals: editing bookings or points, event names/details beyond what `/bookings` returns, notifications.

## Open questions (answered by the user)
- [x] Form: a new small web app with a server side that calls both APIs.
- [x] Stack and name: Node.js, repo `support-console`.
- [x] Auth: out of scope; internal network only, stated in the plan.
- [x] Lookup: by email only.
- [x] Event titles: shown, resolved server-side via `GET /events/{id}`, falling back to the id.
- [x] Peers: bookings via `api-gateway` (`/api/...`), points directly from `points-api`, base URLs in config.
