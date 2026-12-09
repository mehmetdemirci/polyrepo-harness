# Learnings

One row per lesson, kept by `learn.py` (via `/polyrepo:curate`); the user approves each one first. A lesson that comes back is counted, and at two it is flagged for promotion into `rules.md` or a service page; the user approves the rule text. `/polyrepo:curate prune` deletes promoted rows (git keeps the history); rejected rows stay so the lesson isn't proposed again.

| id | date | lesson | source | target | seen | status |
|---|---|---|---|---|---|---|
| Lesson-004 | 2026-12-09 | When a spec covers a query parameter, say what an empty value (?x=, what a blank form field sends) does, not only an absent or a malformed one: feature-001's AC-4 and test rejected limit= with 400 without that being decided (points-api/src/http.js, points-api/test/api.test.js). | bug-001-points-history-empty-limit-returns-400, after feature-001-member-points-history | rules.md#Conventions | 1 | open |
| Lesson-005 | 2026-12-09 | Before a plan says no rules.md decision is touched, grep rules.md for the route, parameter and behaviour the change names, and name each match in the plan. | bug-001-points-history-empty-limit-returns-400/plan | rules.md#Conventions | 1 | rejected: the plan step belongs to the plugin's task skill, not to our rules |
| Lesson-006 | 2026-12-09 | In this monorepo workspace a task's code lives at .worktrees/<id>/polyrepo/<repo>, not .worktrees/<id>/<repo>: take the path from the cd line task.py run prints, or check that package.json is there, before writing a file. | bug-001, same path slip | rules.md#Conventions | 1 | open |
| Lesson-007 | 2026-12-09 | A fresh worktree has no node_modules: run npm ci in each scoped repo before task.py run, or mongodb/amqplib fail to resolve. | chore-001-add-nvmrc-pinning-node-26-to-points-api-/verify | rules.md#Conventions | 1 | rejected: the task skill already says to install dependencies before the tests |
