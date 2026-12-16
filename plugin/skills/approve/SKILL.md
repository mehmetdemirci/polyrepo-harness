---
name: approve
description: >-
  Records the user's approval of the active task's intent, spec and plan. Only the user can run it: a hook records the approval from the typed command, bound to the current text, and refuses while no acceptance criteria exist, the plan's Proof doesn't name each of them, the scope is empty or a repo in scope has no test command. Open questions and [TBD]s don't stop it: the approval message lists them.
argument-hint: "[repo,repo]"
disable-model-invocation: true
allowed-tools: Read Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/task.py" status) Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/task.py" approve *) Skill
---

# /polyrepo:approve

The `UserPromptSubmit` hook has already handled this command before you read it:
- If its message says intent, spec and plan were approved, say so in one line: the task id and the repos in scope. Settle any open questions it lists as you build, and note the answers in the task README › Notes: editing intent, spec or plan voids the approval. Then continue with the stage its message names: Build by invoking `polyrepo:task` with the Skill tool, argument `continue`, or `/polyrepo:verify` when it was approved again past the build. `continue` pre-approves the build's commands, `task.py worktree` first, so they don't ask the user; this skill doesn't.
- If it says approval was refused, nothing is approved: tell the user what it names (no acceptance criteria or an unreadable one, a Proof that doesn't name every AC-n, no scope, an unknown repo, another team's (`<team>:<repo>`) or one not cloned here, no test command, a missing required extension, a missing file, no active task, or a closed one, which `/polyrepo:reopen` brings back), fix it in intent, spec or plan, and ask them to approve again.
- If it says you are outside a polyrepo workspace, nothing changed: tell the user to run it in the workspace folder.
- If there is no message at all, the plugin's hooks are not loaded, or the hook timed out: run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/task.py" status`. If it shows the approval, say so. If not, record it for the user with `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/task.py" approve --by skill`, adding `--repos <repo,repo>` when they typed repos: this skill runs only because the user typed the command, which the model can't start. A refusal reads as the hook's would; handle it as above. If the plan gate blocks the command, the hooks are loaded and only the approval hook timed out: ask the user to type `/polyrepo:approve` once more. After a `via: skill` approval, tell the user the hooks aren't running, so neither is the plan gate, and that a `via: skill` record can't prove they typed the command; suggest a new session, and offer to run `workspace.py doctor` to see why.

Outside that case, never record approval yourself: no `task.py approve`, no writing `approval.json`. The plan gate blocks both.
