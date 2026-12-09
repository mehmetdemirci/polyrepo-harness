---
id: feature-001-member-points-history
title: Member points history
type: feature
owner: polyrepo demo
created_at: 2026-12-09
closed_at: 2026-12-09T19:47:19
merged_at: 2026-12-09T19:49:03
---
# Member points history

Next step: none: merged 2026-12-09.

Where this task is: `task.py status`.

## Release
<!-- Filled after `task.py close`: one pull request per repo, as a set. Per repo the branch (`polyrepo/<id>`), commit message and PR text (linking intent, spec, plan, evidence, review and the other PRs), the merge order for contract changes, and rollback. Add each PR link once it is open; a reopen after PR review is noted here with its reason. -->
One PR (points-api only; no other PR in the set). Branch `polyrepo/feature-001-member-points-history` (worktree `.worktrees/feature-001-member-points-history/polyrepo`, the knowledge repo's worktree, unit `points-api`), against `main`.

**Commit message:** `points-api: member points history (GET /points/{email}/history)`

**PR title:** `points-api: member points history`

**PR text:**
> A member can now see their points history: one line per booking with its points and when they were awarded.
>
> - New route `GET /points/{email}/history?limit=` returns `{email, history: [{bookingId, eventId, points, awardedAt}]}`, newest first, `awardedAt` ISO 8601. `limit` defaults to 100, max 500; anything else is 400. Unknown member: 200 with an empty list. Same email normalisation and 400/503 handling as the balance route.
> - Read-only: uses existing fields of the `points` collection (one document per booking, `_id` = bookingId). points-worker and the `booking.created` contract are untouched; `GET /points/{email}` and `/healthz` behave as before.
> - `src/store.js` now exposes `createStore(collection)` so the queries are testable without MongoDB.
>
> Docs in the hub: intent, spec and plan (with the AC-2 proof moved to `test/store.test.js`, see plan Deviations), evidence and review (approved): `polyrepo/hub/tasks/feature-001-member-points-history/` (`intent.md`, `spec.md`, `plan.md`, `verify.md`).
>
> Evidence: `npm test` 7/7 passing, `verify-secrets` clean, six acceptance criteria met. Not exercised: the real MongoDB sort (tests use a fake collection) and Node 26 (tests ran on Node 20).

**Merge order:** not applicable (single repo, additive route).
**Rollback:** revert the PR; nothing else depends on the route.
**After merge:** `task.py merged feature-001-member-points-history`; `/polyrepo:refresh points-api` so the hub page lists the new route.

## Notes
<!-- Dead ends, decisions made on the way, corrections from the user (each becomes `learn.py add`). Links: ticket, PRs. -->
