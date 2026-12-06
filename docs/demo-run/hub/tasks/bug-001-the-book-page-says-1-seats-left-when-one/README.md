---
id: bug-001-the-book-page-says-1-seats-left-when-one
title: The book page says "1 seats left" when one seat is left
type: bug
owner: polyrepo demo
created_at: 2026-12-04
closed_at: 2026-12-04
merged_at: 2026-12-04
---
# The book page says "1 seats left" when one seat is left

Next step: none: merged 2026-12-04.

Where this task is: `task.py status`.

## Release
<!-- Filled after `task.py close`: one pull request per repo, as a set. Per repo the branch (`polyrepo/<id>`), commit message and PR text (linking intent, spec, plan, evidence, review and the other PRs), the merge order for contract changes, and rollback. Add each PR link once it is open; a reopen after PR review is noted here with its reason. -->

**Committed and pushed to origin on the user's yes (web `a80738b`; e2e-tests has its own commit on the same branch name). No PRs opened: origin is a local bare repo.** Two PRs as a set, branch `polyrepo/bug-001-the-book-page-says-1-seats-left-when-one` in each repo. Task files: `hub/tasks/bug-001-the-book-page-says-1-seats-left-when-one/` (intent.md, spec.md, plan.md and its approved revisions in `plans/`, verify.md for evidence, review in review.json).

**Merge order:** no contract changed, so either order works; merge `web` first so the e2e test lands with the fix it proves. Merging `e2e-tests` alone would turn its UI suite red until `web` lands.
**Rollback:** revert each PR. They are independent, text-only and test-only.

### web
Commit: `Fix singular label on book page: "1 seat left"`
PR text: The book page said "1 seats left" when exactly one seat remained. A new `formatSeatsLeft(n)` returns "1 seat left" for 1 and "N seats left" otherwise, and `BookPage` uses it. `EventCard` is deliberately unchanged (out of scope). `npm test` now also runs the helper's unit test, which fails before the fix, via a separate `tsconfig.test.json`; `tsconfig.json` excludes test files and `.gitignore` ignores `dist-test/` so the SPA build is unaffected. Evidence: web `npm test` 16 passed, `verify-secrets` clean, `verify-e2e` passed. Review: approved, no findings. Pairs with the `e2e-tests` PR, which proves the label in the browser (AC-3). Links: intent, spec, plan, verify.md and the review in the task folder above.

### e2e-tests
Commit: `Add UI test: book page says "1 seat left" when one seat remains`
PR text: Adds one test to `tests/ui.spec.ts`, the file the required `verify-e2e` check runs. It books the last seeded event with 1 to 9 seats down to one seat through the API (booking nothing on a rerun), asserts through the API that exactly one seat remains, then expects "1 seat left" and no "1 seats left" on `/#/book/<id>`. Seen red against the old label, green with the fix. It permanently drains that one event to one seat on the stack it runs against; the 409 test is unaffected. Evidence: `verify-e2e` on a fresh stack passed (11 API, 3 UI) and `npm test` passed (18). Review: approved, no findings. Depends on the `web` PR for the fix. Links: the task folder above.

## Notes
<!-- Dead ends, decisions made on the way, corrections from the user (each becomes `learn.py add`). Links: ticket, PRs. -->
