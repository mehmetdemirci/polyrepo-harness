# Learnings

The plugin's own loop, applied to this repo; the rules it produces live in `AGENTS.md`, which stays short. When a review, a test, a validator or the maintainer corrects a change and no doc already states the lesson, add a row (the next `Lesson-NNN`, the date, the source). A number is an id, not a position: it never changes, and a deleted row's number isn't used again, so gaps are expected and a commit or rule that names a lesson keeps naming the same one. When the same lesson comes back, raise `seen`; at 2, turn it into a rule in `AGENTS.md` and delete the row. Nothing private or employer-related goes here: this file is public.

| id | date | lesson | source | seen |
|---|---|---|---|---|
| Lesson-001 | 2026-12-05 | Examples in docs use the repo's own demo systems (ticketing, loyalty, their repo names), not invented ones. | maintainer, docs/concepts.md peers example | 1 |
| Lesson-002 | 2026-12-06 | Check a skill's tool names against a live session's `system/init` tool list: on macOS and Linux Claude Code leaves Grep and Glob out of the main session, so "use Grep, not `grep`" pointed at a tool that wasn't there. | live demo run (B) | 1 |
| Lesson-003 | 2026-12-06 | A CI rehearsal on macOS doesn't prove Linux file ownership: Docker Desktop lets any container user write to a bind mount, so the KrakenD image, which drops to its own user, passed here and failed on the runner. A container that writes into a mount runs as the caller (`--user "$(id -u):$(id -g)"`); to rehearse, use a named volume owned by another uid. | GitHub CI, demo-gateway | 1 |
| Lesson-005 | 2026-12-07 | Before a release, walk the installed copy end to end as a new user, in each setup: a guard written for the knowledge repo left the hub folder it holds removable by name (`rm -rf polyrepo/hub`), and messages named a unit for a file outside it. | dry run of the published plugin | 1 |
