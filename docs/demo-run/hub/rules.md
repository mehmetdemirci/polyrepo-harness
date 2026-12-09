# Rules

Only what the code or a finished task proved, each with its source. `/polyrepo:curate` adds entries after a human approves them, and prunes the ones that no longer earn their place. Keep this file to at most 100 lines.

## Decisions
<!-- Decision-001 — <decision in one line> · YYYY-MM-DD · source: tasks/<id> or repo/path · why · consequence -->

## Pitfalls
<!-- Symptom → cause → how to avoid · source. Things that went wrong at least twice. -->

## Conventions
<!-- Naming, branching, commits, testing, error handling: only what the code doesn't already make obvious. -->
- A UI acceptance criterion is proved by a Playwright test that fails before the fix and runs in the required `verify-e2e` check (a spec the check runs, e.g. `e2e-tests/tests/ui.spec.ts`), never by someone looking at the page: a manual look blocks close and forces a re-approval. · source: tasks/bug-001-the-book-page-says-1-seats-left-when-one (L-006)

<!-- extension:no-magic-strings -->
- **No magic strings for shared names.** A route path, event routing key, exchange, queue or collection name, status value or configuration key that the code uses in more than one place, or that another repo also uses, is a named constant (or a configuration entry) in that repo, and the code refers to it. A new repeated literal for one of these is a review finding: name the constant, and cite where the other repos declare the same value. (Extension `no-magic-strings`.)
<!-- /extension:no-magic-strings -->
