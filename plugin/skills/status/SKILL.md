---
name: status
description: >-
  Shows the state of the polyrepo-harness workspace: active task and gate state, tasks in flight, stale service pages, open [TBD]s and what is due for curation, or one task's timeline. Use when the user asks where things stand ("status", "what's next?", "where were we?").
argument-hint: "[task id]"
allowed-tools: Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/task.py" *) Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/workspace.py" *) Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/learn.py" *) Read Grep Glob
---

# /polyrepo:status

The state below was computed by the plugin's scripts as this skill loaded; don't run them again (only a task id, below, needs one more run).

## Active task
!`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/task.py" status`

## All tasks
!`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/task.py" list`

## Service pages
!`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/workspace.py" stale`

## Curation
!`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/learn.py" check`

## Open [TBD]s
!`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/workspace.py" tbd`

## Report
Summarize the above briefly, in this order: the active task, its stage and plan status (from `task.py status` above) and "Next step" (from `hub/tasks/<id>/README.md`); other tasks in flight; pages to refresh; what is due for curation. Then, from the open `[TBD]`s above, name those that block a contract or a task, the most important first. End with the one command the user should run next.

## With a task id
If the user gave a task id (`$ARGUMENTS`), run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/task.py" status <id>` once and report that task's timeline instead, in order and with its times: approvals and plan versions, test and check runs, reviews, reopens, close, merge. Say what failed most often, and the next step.
