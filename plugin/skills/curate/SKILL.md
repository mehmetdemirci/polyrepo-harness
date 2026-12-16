---
name: curate
description: >-
  Records lessons in the hub and prunes what no longer earns its place. Use right after a correction ("no, that's wrong", "remember this", "we always do X"), when a task closes, and with "prune" when hub files are over budget or a rule contradicts the code.
argument-hint: "[task id] [add 1 3, reject 2: why] | what happened | prune"
allowed-tools: Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/learn.py" *) Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/task.py" *) Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/workspace.py" extensions *) Read Grep Glob Edit Write Skill
---

# /polyrepo:curate

The team's `curate-*` extensions (computed as this skill loaded):
!`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/workspace.py" extensions --step curate`

**Standing rule:** the agent proposes, the user decides. Nothing is added to or removed from the hub before the user approves that item.

`learn.py` (`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/learn.py" <cmd>`) owns the ids, the repeat count and the status in `hub/learnings.md`; you write the words. Edit those by hand only for the undo its message names, and to give the newer of two rows with one id the next free id.

## Learn (default)
1. For a task: its rows in `hub/learnings.md` (sources `<task id>/<stage>`) are already recorded; don't add them again. Start from the session and, once the task has one, `verify.md` › Review, and draft one new lesson per correction, per review finding or pull request comment that found a real problem, and per friction you hit yourself (a gate block you didn't expect, a hub fact the code contradicted, a command in a service page that failed): the lesson as a rule an agent can follow, naming the kind of situation it applies to so it fires on another task ("when a task changes an event's payload, …"; a Gotcha stays a fact with its source), its evidence (`<task id>/<stage>`, then any `repo/path`), and its **target**. Fix the harness, not the model: ask which part let the mistake happen (a missing rule, a wrong or missing hub fact, a missing check, an unclear step) and target that part (a check or a step: see below): a section of `hub/rules.md` (`--target rules.md#Conventions`), or, for one repo only, the "Gotchas for agents" of `hub/services/<repo>.md` (`--target services/<repo>.md#Gotchas`). Targets stay in the hub: it is the one versioned, shared repo. A missing check or an unclear step isn't yours to write: tell the user the fix (a required check, a changed step) and target the rule that covers it until they add it. A task whose README says `follows: <id>` (a bug a merged task shipped): also draft one lesson on what let it through that task, its spec, its tests or its review, with the evidence `<task id>, after <id>`, unless the user says nothing there could have caught it.
2. Show the drafts, numbered; the user approves or rejects each. Ask them to answer with `/polyrepo:curate`, the task id if there is one, then their picks (for example `/polyrepo:curate feature-001 add 1 3, reject 2: already in rules.md`, and `promote <n>` for a lesson ready to promote): an answer typed that way comes with this skill's pre-approval, so recording it asks nothing more. With such an answer, go to step 3 with the drafts you showed; if they aren't in this conversation any more, show them again and ask, never apply the numbers to new drafts. A draft the answer doesn't name stays unrecorded. Specific beats vague: "be careful with X" is not a lesson; "Bookings decrement seats in the same transaction as the outbox insert (booking-api/…)" is. A lesson claims only what its evidence shows: where a mistake had several possible causes and nothing shows which, narrow it to what is shown or don't propose it.
3. Approved → `learn.py add "<lesson>" --source <evidence> --target <target>`. If it reports the lesson was seen before (or you know it was: `--again Lesson-003`), check the text it matched: the match is by shared words. A different lesson: undo what its message names (the count, and the source it added) in `hub/learnings.md`, then add it with `--new`. If it reports that a rule already says this, check the rule it quotes (the match is by words too) and do what its message says (for a team extension's rule, the sharper wording goes in its `RULE.md`); the user approves it with `promote <n>`, and that sharper rule is its promotion (or the check, once added), however often the lesson was seen: once it is written, `learn.py mark <id> promoted`. A real repeat is ready to promote: show the user the exact text for the target, write it once they approve (`promote <n>` in their answer), ending with its source and the lesson's id (`· source: <task id> (Lesson-003)`), then `learn.py mark Lesson-003 promoted`. Rejected → add it and `learn.py mark <id> rejected --reason "..."` (their reason, else "rejected by the user"); `learn.py add` then refuses the same lesson, so it isn't proposed again.

4. Invoke each `curate-*` extension listed at the top with the Skill tool.
4a. For a closed task, run `learn.py check` too: if it reports anything, go on with Prune below now, its candidates numbered after the lessons (the user answers `/polyrepo:curate prune 1 3, keep 2: <why>`).
5. For a closed task, its pull requests come next: `/polyrepo:verify` steps 8-9 (in a new session, invoke `/polyrepo:verify`, which resumes at step 8 once the lessons are recorded).

## Prune
Run on `prune`, and propose it yourself when `learn.py check` reports anything (the session start shows "Curate due"): a file over budget (`learn.py check` names it and its limit), promoted rows in `learnings.md`, one lesson id on two rows (two branches each gave it), a lesson ready to promote, or a citation in `rules.md`, `system/` or a service page of a file or line the code no longer has. Also after a model upgrade.

For each candidate say what goes and why, one line each:
- **Obsolete:** the cited code is gone or now says otherwise (the code wins; quote it).
- **Redundant:** a duplicate, or already obvious from the code, the linter or the tests.
- **Absorbed:** the model now does it unprompted. Keep rules that guard against costly mistakes even so.
- **Done:** a `promoted` row in `learnings.md` (keep `rejected` rows: they stop the lesson from coming back).
- **Too long:** a service page section that can shrink to its facts and sources; in `CLAUDE.md`, a line only some tasks need, which moves to `rules.md` (keep its `AGENTS.md` pointer and the gate lines).

Rules between `<!-- extension:<name> -->` markers come from `hub/skills/<name>/RULE.md`, the team's extensions: never prune them here; suggest a change to the RULE.md instead.

The user approves per item. Then delete or shorten in place; never rewrite what remains, and never renumber lessons: an id stays, gaps are expected. Git keeps the history, so nothing is archived to another file. Report the line counts before and after.

Fewer, sharper rules beat a long list: every line here is read by every future session.
