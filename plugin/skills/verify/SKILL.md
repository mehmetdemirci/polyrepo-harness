---
name: verify
description: >-
  Verifies, reviews, closes and releases the active polyrepo-harness task: evidence, the approved tests, an independent review, lessons, PRs. Use when its build is done.
allowed-tools: Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/task.py" *) Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/workspace.py" *) Bash(git -C * status *) Bash(git -C * diff *) Read Grep Glob Edit Write Skill
---

# /polyrepo:verify

Current state and the team's `verify-*` extensions (computed as this skill loaded):
!`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/task.py" status`
!`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/workspace.py" extensions --step verify`

- Read and write files with Read, Edit and Write, and search with Grep and Glob, or with plain `grep` and `find` where Claude Code has no such tools; not `cat`, `sed` or a heredoc in the shell. Run each command on its own with its path written out (`git -C <path>`, no `cd X &&` but before `gh pr create`, which has no `-C`, no shell variables): those forms match what this skill pre-approves; any other asks the user each time.

## Verify
No active task, but `task.py status` lists one awaiting merge whose lessons or PR texts aren't written yet? Go on from step 7 for it, or from step 8 if `learnings.md` already has its lessons.

1. **Tests:** for each scoped repo, `task.py run <repo>`: it runs the command approved with the plan, streams the output and records the exit code and a code fingerprint (`evidence.json`, plus a row in `verify.md`). A failure is evidence too: back to Build, fix, run again. A test that fails only now and then is a finding, not noise: don't rerun it until it passes, skip it or add a wait; tell the user what it does. Give each `task.py run` and `task.py check` the shell tool's longest timeout, 10 minutes (the default is 2): a run cut off records nothing. A suite that needs longer: tell the user; a faster command for evidence (`workspace.py set-repo <repo> --test`) takes a new /polyrepo:approve, since the approval holds the commands.
2. **Extensions:** invoke each `verify-*` skill listed at the top with the Skill tool; none listed, none to run (a peer team's extensions are theirs). Run the required checks (`task.py status`) with `task.py check --all`: in the team's order, each with its approved command, recorded, stopping after the first check that fails (`task.py check <name>` runs one); close needs it passing. Optional ones go in `verify.md` › Checks, with their result.
3. **Criteria:** for each `AC-n` in `spec.md`, a row in `verify.md`: `| AC-n | yes | <test and file, or recorded run> |`. "yes" only when that evidence exercises the behaviour; otherwise "no", and back to Build. A check you couldn't run (a missing tool, no network) is "no" with that reason, never a pass.
4. **Contracts:** for each contract in `spec.md`, confirm every producer and consumer was updated (grep the field, route or routing key across the repos).

## Review
5. Launch the `polyrepo:reviewer` subagent in the foreground (`run_in_background: false`, where the Agent tool has it) and wait for it: close needs its verdict, and this skill's pre-approved commands and the Skill tool hold only in its own turn, so a background reviewer's return would ask the user for each again. Give it the task folder path and, per repo, the changed and new files with their paths (`git -C .worktrees/<id>/<repo> status --short -uall`, so a new folder is listed file by file; for a monorepo's unit `.worktrees/<id>/<knowledge repo>/<unit>`, or `git -C <repo>` for a repo built in place; and `diff --stat` against the base for anything committed; `git -C` from the workspace root, not after a `cd`). Its prompt names the task folder and the changed files and nothing about its verdict: the hook doesn't record a review whose prompt steers it. It reads the code itself and checks goal, bugs, security, contracts, scope and `rules.md`; a hook records its verdict in `review.json`. Note in `verify.md` › Review how each finding was handled. "Changes requested" → back to Build, fix, then from step 1 again: any code change voids earlier runs and the review. Make no edits while the reviewer reads, and for a second look start a new reviewer: one continued after it answered isn't recorded.

## Close, Learn, Release
6. `task.py close`. It refuses unless every criterion is met with evidence, every scoped repo's approved tests and required checks pass, and the review approves, all for the code as it is now.
7. **Learn, now, while the session still remembers:** invoke `polyrepo:curate` with the Skill tool, the task id as its argument, rather than drafting lessons here: curate also records the ones the user rejects, so they aren't proposed again. It gathers the lessons recorded along the way and adds what this run taught (the closed task is no longer the active one).
8. In the task `README.md` › Release, one pull request per repo, as a set: commit message and PR text that links intent, spec, plan, evidence and review **and the other PRs of the set**; for contract changes, the merge order (tolerant consumers → producers → cleanup) and rollback. The branch is the task's `polyrepo/<id>` in each worktree (a repo built in place: its current branch); each PR goes against the branch close named for it, else the repo's default branch. Show the user these texts; on their yes, commit, push and open the PRs yourself (commit and push with `git -C <worktree path>`, the path written out; open each PR with `cd <worktree path> && gh pr create`, since `gh` has no `-C`) (commits are free; after close the gate lets a push or PR through while it carries the code close saw), or leave it to them if they prefer. A PR carries the repo's code only: the task's records, rules and lessons stay in the knowledge repo's own checkout and are committed there, apart; in a monorepo too, whose task branch holds no hub change (its worktree's `hub/` is a read-only copy).
9. Tell the user what comes next, in order:
   - A human reviews and merges each PR. If a review asks for changes, reopen the task with `task.py reopen <id> --reason "<what the review asked>"` (or the user types `/polyrepo:reopen`); it returns to Build in the same approved scope, and Verify and Review run again.
   - Once the user confirms the PRs are merged: `task.py merged <id>` (it removes the task's clean worktrees, if any; the branches stay), the user updates each repo's base branch so the next task starts from the merged code, and `/polyrepo:refresh <repos>` if a contract changed or a planned repo now exists (in a new system, `/polyrepo:init` again), so the map stays true.
   - The next task is best started in a new session: the hub carries the context, and a fresh context keeps the next task's details from mixing with this one's.

## If something fails
| What happened | Do this |
|---|---|
| `task.py run` exits non-zero | Read the failing output, fix it in Build (inside the scope), run that repo again. Never edit the test command to make it pass. |
| `no test command for <repo>` (at approval) | Ask the user which command proves that repo works, record it with `workspace.py set-repo <repo> --test "<cmd>"`, and ask them to approve again. |
| The test needs services that aren't running | Say which ones; ask the user to start them (e.g. `docker compose up -d`) rather than skipping the repo. |
| `close`: checkouts changed since approval, outside the task's worktrees | Show the user the checkouts it names. A change you made there belongs in the task's worktree (`task.py status` prints its path): move it, and undo it in the checkout on their yes; a repo outside the scope needs a plan change and a new approval first. A change of their own: they type `/polyrepo:approve` again, which takes the checkouts as they are. |
| `close`: this checkout has no record of the checkouts at approval | The task was approved in another checkout, or dropped and brought back: ask the user to approve again here. |
| `close`: an AC not shown as met | Add its row with evidence, or go back to Build if it isn't met. Never mark it met without evidence. |
| `close`: no review, or changes requested | Run `polyrepo:reviewer` (again after fixes). Give it changed file paths, not a summary of the diff. If the user disagrees with a finding, only they can overrule it, by typing `/polyrepo:override-review <reason>`. |
| `close`: the code changed after the run or the review | Run that repo's tests and the reviewer again; any edit voids both. |
| A run or check is stale right after it passed, or "the code changed while … ran" | The command itself writes a file in the repo (a report, a cache), or something was edited while it ran: ask the user to git-ignore what it writes, then run again with no edits in between. |
| `failed N times in a row in this approval round (gates.maxRounds …)` | Stop: don't run it again or work around it. Tell the user what was tried, what failed and what you would change. They type `/polyrepo:approve` to go on (after a plan change if the approach changes), or `/polyrepo:override-review <reason>` for a review they overrule. |
| `close`: a required check not run, failed or stale | `task.py check --all` (or `check <name>`); fix what it reports in Build. If its files in `hub/skills/` changed after approval, the user approves again. |
| An extension listed at the top is `not loaded this session` | Run `workspace.py link-extensions` yourself and ask the user to start a new session; record it in `verify.md` › Checks as not run. |
| `review not recorded: its prompt …` / `a prompt it got …` | Run a new reviewer with only the task folder and the changed files. |
| `review not recorded`: the code changed while it read, or it was continued | Start a new reviewer and make no edits until it answers. |
| `close`: intent, spec or plan changed | The approval lapsed: ask the user to approve again, then rerun tests and review. |
| A PR review asks for changes after close | Edits are blocked: the task is closed. Reopen it: `task.py reopen <id> --reason "..."`; never start a new task for the same change. |
| The reviewer finished but `review.json` wasn't written | The hook says why (no active task with an approved plan). Fix that, then run the reviewer again. |
