---
id: feature-002-add-admin-cli-support-cli-listing-a-cust
title: Add admin-cli: support CLI listing a customer's bookings by email
type: feature
owner: polyrepo demo
created_at: 2026-12-04
closed_at: 2026-12-04
merged_at: 2026-12-04
---
# Add admin-cli: support CLI listing a customer's bookings by email

Next step: none: merged 2026-12-04.

Where this task is: `task.py status`.

## Release
<!-- Filled after `task.py close`: one pull request per repo, as a set. Per repo the branch (`polyrepo/<id>`), commit message and PR text (linking intent, spec, plan, evidence, review and the other PRs), the merge order for contract changes, and rollback. Add each PR link once it is open; a reopen after PR review is noted here with its reason. -->

### Pull request set (one repo: admin-cli)
- **Branch:** `main`, built in place (a new repo; no worktree). Pushed to `origin` once the user confirms the remote path.
- **Commit message:** `Add admin-cli: list a customer's bookings by email, with cancelledAt` (first commit); `admin-cli: name the bookings route, make the AC-5 stack test fail instead of skip` (review rounds 1-3).
- **PR title:** Add admin-cli: support CLI listing a customer's bookings by email
- **PR text:**
  - What: new read-only `admin-cli bookings <email> [--api-url] [--json]`; calls `GET /api/bookings?email=` on the gateway, prints id, event id, quantity, status and `cancelledAt` (`-` for confirmed), `No bookings for <email>` when empty, one stderr line and a non-zero exit on errors. Node >=26, no runtime dependencies.
  - Links: intent.md, spec.md (AC-1 to AC-5), plan.md (Deviations: Node 26 container test command, `ADMIN_CLI_REQUIRE_STACK`), verify.md (evidence and review: rounds 1 and 2 changes requested on evidence only, round 3 approved).
  - Evidence: unit tests 9/9 plus AC-5 (`test/stack.test.js`) 10/10 with 0 skipped against the compose stack, run in `node:26-alpine`; `verify-e2e` (11 API + 3 UI) and `verify-secrets` pass.
  - Other PRs of the set: none; this is the only repo in scope.
  - Merge order and rollback: no contract changes, so no order. Rollback: delete the repo and `hub/services/admin-cli.md`; nothing depends on it.
  - After merge: `task.py merged <id>`, then `/polyrepo:refresh admin-cli` (the service page still says "planned").

## Notes
<!-- Dead ends, decisions made on the way, corrections from the user (each becomes `learn.py add`). Links: ticket, PRs. -->
