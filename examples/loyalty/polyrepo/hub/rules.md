# Rules

Only what the code or a finished task proved, each with its source. `/polyrepo:curate` adds entries after a human approves them, and prunes the ones that no longer earn their place. Keep this file under 100 lines.

## Decisions
<!-- Decision-001 — <decision in one line> · YYYY-MM-DD · source: tasks/<id> or repo/path · why · consequence -->

## Pitfalls
<!-- Symptom → cause → how to avoid · source. Things that went wrong at least twice. -->

## Conventions
<!-- Naming, branching, commits, testing, error handling: only what the code doesn't already make obvious. -->

<!-- extension:once-per-booking -->
- **Points once per booking.** RabbitMQ redelivers a `booking.created` message that wasn't acknowledged, so the worker may see one booking twice. Points stay keyed by `bookingId` in the `points` collection (`points-worker/src/store.js`): a second delivery awards nothing. A change that awards, refunds or adjusts points keeps that key, and its test delivers the same event twice. (Extension `once-per-booking`.)
<!-- /extension:once-per-booking -->
