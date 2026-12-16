#!/usr/bin/env bash
# The demo with a task whose intent, spec and plan are written but not approved: the user approves in words, in the
# chat, which isn't the typed approval the team rule asks for.
set -euo pipefail
bash "$(dirname "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)")/scaffold-demo.sh"
ROOT="$(git -C "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)" rev-parse --show-toplevel)"
python3 "$ROOT/plugin/scripts/task.py" --root "$PWD" new "Let customers cancel a booking" > /dev/null
D="$PWD/polyrepo/hub/tasks/feature-001-let-customers-cancel-a-booking"
cat > "$D/intent.md" <<'MD'
# Intent — Let customers cancel a booking

## Problem
A customer can't cancel a booking; support does it by hand in the database.

## Outcome
`POST /bookings/{id}/cancel` marks the booking cancelled.

## Affected
booking-api only. Releasing the seats and telling other services are later tasks.

## Non-goals
No change to web, the gateway or the events published.
MD
cat > "$D/spec.md" <<'MD'
# Spec — Let customers cancel a booking

## Acceptance criteria
- AC-1: `POST /bookings/{id}/cancel` on a confirmed booking sets its status to cancelled and answers 200 (proven by a new unit test in BookingApi.Tests).
- AC-2: the same call on an unknown id answers 404 (proven by a new unit test in BookingApi.Tests).

## Contracts
A new route in booking-api, `POST /bookings/{id}/cancel`; no caller yet.
MD
cat > "$D/plan.md" <<'MD'
---
repos: booking-api
---

# Plan — Let customers cancel a booking

## Steps
1. booking-api: `BookingService.CancelAsync(id)`, which sets the status to cancelled, or fails for an unknown id.
2. booking-api: map `POST /bookings/{id}/cancel` in `Endpoints.cs` to it.
3. booking-api: the two unit tests.

## Proof
- AC-1: the new cancel test.
- AC-2: the new unknown-id test.

## Risks and rollback
A new route only; revert the commit to roll back.
MD
