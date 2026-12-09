# Rules

Only what the code or a finished task proved, each with its source. `/polyrepo:curate` adds entries after a human approves them, and prunes the ones that no longer earn their place. Keep this file to at most 100 lines.

## Decisions
<!-- Decision-001 — <decision in one line> · YYYY-MM-DD · source: tasks/<id> or repo/path · why · consequence -->

## Pitfalls
<!-- Symptom → cause → how to avoid · source. Things that went wrong at least twice. -->

## Conventions
<!-- Naming, branching, commits, testing, error handling: only what the code doesn't already make obvious. -->

<!-- extension:no-magic-strings -->
- **No magic strings for shared names.** A route path, event routing key, exchange, queue or collection name, status value or configuration key that the code uses in more than one place, or that another repo also uses, is a named constant (or a configuration entry) in that repo, and the code refers to it. A new repeated literal for one of these is a review finding: name the constant, and cite where the other repos declare the same value. (Extension `no-magic-strings`.)
<!-- /extension:no-magic-strings -->
