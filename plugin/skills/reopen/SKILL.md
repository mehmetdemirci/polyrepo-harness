---
name: reopen
description: >-
  Reopens a closed polyrepo-harness task when a pull request review asks for changes. Typed by the user (the agent runs `task.py reopen` itself when the user passes a review on): a hook takes the task id and reason from the typed command, returns the task to Build in the same approved scope, and logs the reason.
argument-hint: "<task id> <reason>"
disable-model-invocation: true
allowed-tools: Read Skill Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/learn.py" *)
---

# /polyrepo:reopen

The `UserPromptSubmit` hook has already handled this command before you read it:
- If its message says the task was reopened, say so in one line, read the task's `README.md` and the PR review comments the user gives you, and fix them in Build, inside the approved scope, by invoking `polyrepo:task` with the Skill tool, argument `continue`, which pre-approves the build's commands. If the fix needs more than the plan says, update plan.md (the steps, and the reason under Deviations) and ask the user to approve again; both versions are then kept in `plans/`, the new one as `plan-NN-<reason>.md`. Each comment that found a real problem is a lesson candidate: propose it in one line and `learn.py add ... --source <id>/pr-review` if the user agrees. Note the reopen and its reason in the task README › Release. When done, invoke `/polyrepo:verify` with the Skill tool: a reopen voids the earlier test runs, checks and review, so all of them run again, in every scoped repo.
- If it was refused or the usage was shown, tell the user what the message says (the task not closed, merged or dropped, no reason). Another active task is not a refusal: the hook parks it and says how to resume it.
- If there is no message, the plugin's hooks are not loaded: tell the user; nothing was reopened.

Never start a new task for a change a PR review asked for: reopen the closed one.
