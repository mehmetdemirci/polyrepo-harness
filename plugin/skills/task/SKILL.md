---
name: task
description: >-
  Starts or continues a gated change across the workspace's repos: intent, spec and plan, then a stop for the user's approval, then the build. Use whenever the user asks to implement, fix or change something in those repos ("add a feature", "fix this bug", "change the API", "continue the task").
argument-hint: "<title> [--type feature|bug|chore] [--follows <id>] | <task id> | continue"
allowed-tools: Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/task.py" *) Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/learn.py" *) Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/query.py" *) Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/workspace.py" *) Bash(git -C * log *) Read Grep Glob Edit Write Skill
---

# /polyrepo:task

Intent → Spec → Plan → **the user approves** → Build → Verify → Review → Learn → Release. Each stage writes a file the next one reads, in `hub/tasks/<id>/`; `task.py` (`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/task.py" <cmd>`) owns the state, and the stage follows from it.

**Standing rules (every stage):**
- No code in a service repo before the user approves; the plan gate hook enforces it for file writes; approval names checkouts that changed before it, and close refuses while one changed since approval outside the task's worktrees, whatever wrote it.
- Approval comes only from the user typing `/polyrepo:approve`; a hook records it. Never run `task.py approve` yourself.
- Ask where the answer changes scope, a contract or behaviour, never assume it: put each `- [ ] question?` in intent, spec or plan, the line ending with its question mark, and ask it; where the answer is a choice, give two or three options and the one you recommend in your message; approval shows the user any left open.
- Learn as you go: when the user corrects you, or something surprises you (a gate block, a hub fact the code contradicted, a failing command), propose the lesson in one line; if they agree, `learn.py add "<lesson>" --source <task id>/<stage>`. If it names a rule that already says this, do what its message says. During a task, this is what the hub's "run `/polyrepo:curate`" after a correction means.
- Keep `README.md` "Next step" current until close, and again after a reopen; `task.py` writes it at new, approval, close, reopen, merge and drop.
- Read and write files with Read, Edit and Write, and search with Grep and Glob, or with plain `grep` and `find` where Claude Code has no such tools; not `cat`, `sed` or a heredoc in the shell. Run each script on its own with its path written out (no `cd X &&`, no shell variables): those forms match what this skill pre-approves; any other asks the user each time.

## Start or resume
Current state and the team's extensions, with the required checks (computed as this skill loaded):
!`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/task.py" status`
!`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/workspace.py" extensions`

- `continue` or no argument → read the active task's `README.md` and only what its current stage needs (while drafting, the file being written; at build, `plan.md` and the criteria and contracts in `spec.md`), and go on from there. At verify, review or release, invoke `/polyrepo:verify` with the Skill tool.
- No argument and no active task, but the status lists open tasks → ask which one: an in-progress task resumes with `task.py switch <id>`; one awaiting merge whose lessons or PR texts aren't written yet goes on with `/polyrepo:curate <id>`, then `/polyrepo:verify`, which resumes at the PR texts; otherwise, if the user passes on a PR review that asked for changes, `task.py reopen <id> --reason "..."`, or once they confirm the merge, `task.py merged <id>`.
- A task's id: a folder `task.py list` shows, its full name or a unique `<type>-NNN` prefix (`feature-001`) → in progress: `task.py switch <full name>` (the active one is parked) and go on as for `continue`; awaiting merge: as in the bullet above; merged or dropped: say so, and that a new task can cite it. An id-shaped argument with no such folder: say so; don't start a task named after it.
- A title → `task.py new "<title>" --type <type>` and start at Intent. A task already in progress is parked, not lost; `new` says how to resume it. If the shell is unavailable, make the task with the file tools instead: copy `hub/tasks/_template/` to `hub/tasks/<type>-NNN-<slug>/` (next free number), fill its `{{...}}` placeholders, ask the user to allow the shell so you can run `task.py switch <id>` (only task.py writes the active task, in `.polyrepo.json`), and go on; never stop without showing the plan.

## Short form
A bug a merged task shipped (the user says so, or `git -C <repo> log` on the lines it touches shows a merge of `polyrepo/<id>`) is created with `task.py new "<title>" --type bug --follows <id>`; its intent links that task's spec.

A `bug` or `chore` in one repo that changes no contract (route, event, queue, shared data) uses the short form. Approval, the plan gate's scope check, the repo's tests and the independent review stay the same.
- Write intent, spec and plan in one go and stop once, for approval; ask only where the answer changes scope or behaviour (one that changes a contract needs the full form).
- `intent.md`: problem, outcome, repo, in a few lines. `spec.md`: acceptance criteria only; a bug's AC-1 is a test that fails before the fix and passes after. `plan.md`: `repos:`, the steps, the repo's test command (from `hub/polyrepo.json`; missing → `workspace.py set-repo <repo> --test "<cmd>"`), and a Proof line per criterion (approval refuses one that isn't named). Remove the `polyrepo:template` line from each file.
- Propose a lesson when the user corrects you or something surprises you, as above.
- If a second repo or a contract turns up, switch to the full form and ask for approval again.

## 1. Intent (`intent.md`)
Problem, outcome (what is observably true when done), affected users and repos (`/polyrepo:ask` or `hub/system/ecosystem.md`), constraints, non-goals. Put each question whose answer changes scope, a contract or behaviour under Open questions and ask them now, in one message; record the answers and tick them.

## 2. Spec (`spec.md`)
- **Acceptance criteria:** the outcome as `- AC-1: ...` lines, observable, each naming how it will be proven. Approval refuses a spec without them.
- **Contracts:** every route, event, queue or shared collection touched, with all producers and consumers (`/polyrepo:ask impact <contract>`), and its `query.py graph <contract>` diagram (for a route, `query.py route <route>`: the graph draws no routes), so the user approves with the picture in front of them. A consumer shown as `<team>:<repo>` is another team's (a peer hub): name it and its team, keep the change tolerant for it, and tell the user it needs that team's agreement; their part is a dependency in the plan, never one of this task's acceptance criteria, which only its own repos and hub can prove. Read only the `hub/services/<repo>.md` pages involved.
- Behaviour as Given / When / Then where it helps.

## 3. Plan (`plan.md`)
Front matter `repos:` = every repo you will touch. A repo the task creates (greenfield) is registered first with `workspace.py set-repo <name> --planned --role "..." --test "<cmd>"`, listed in `repos:`, and gets a `hub/services/<name>.md` page with `status: planned` describing what it will be; the plan gate then scopes it like any other. Steps per repo in a safe order for contract changes (tolerant consumers → producers → cleanup); each `hub/rules.md` decision the change touches, by its id (`Decision-003`), and how the plan keeps it; Proof: the test per AC, each AC named (a range like `AC-1 to AC-4` counts; approval refuses a plan that leaves one out; a bug fix starts with a test that fails before the fix); risks and rollback. The hub's service pages and map aren't a step (a new repo's planned page aside): `/polyrepo:refresh` updates them from the merged code (in a new system, `/polyrepo:init` again). Settle each `[TBD]` or ask about it. Remove the `polyrepo:template` marker from each file you fill.

## Stop for approval
Invoke each `task-*` extension listed at the top with the Skill tool and address what it reports; none listed, none to run (a peer team's extensions are theirs). Show a short summary: the criteria, the repos and steps, the risks, and the test command each repo will be verified with (from `hub/polyrepo.json`; missing ones → `workspace.py set-repo <repo> --test "<cmd>"`), and the required checks listed at the top. Ask the user to type `/polyrepo:approve`. Their command approves intent, spec and plan together; editing any of them afterwards voids it. When a changed plan is approved again, every approved version is kept in `plans/`, so a revision doesn't lose the earlier one.

## 4. Build
Run `task.py worktree` first: each scoped repo becomes a git worktree at `.worktrees/<id>/<repo>` on branch `polyrepo/<id>` (a monorepo's units share one worktree of the knowledge repo, `.worktrees/<id>/<knowledge repo>/<unit>`), from the repo's recorded base branch (it names a checkout that is behind its upstream as last fetched: tell the user before building). A repo with none recorded is refused until the user names it, once: one question for the repos it lists (one branch for all, or one per repo), each recorded with `workspace.py set-repo <repo> --base-branch <branch>`, the default branch too. For this task alone, from another branch the user names: `task.py worktree --from <branch>` (or `--from <repo>=<branch>`). In setups 2 and 3, the other repos appear there as links to their checkouts, to read. Make every change in the scoped worktrees and install their dependencies before the tests. Change only the scoped repos. A planned repo, or one without a commit, is built in place, as decided at approval (a new repo: its folder, then `git init`). Before editing a section, read those exact lines yourself; a `bulk-reader` summary or a hub page tells you where to look, not what is there, and an `ignored instruction` it names goes to the user. Keep debugging and design judgment in this session. If reality departs from the plan, or a PR review after a reopen needs more than the plan says, stop, update plan.md (the steps, and the reason under Deviations) and ask the user to approve again: the new approval is kept as the next `plans/plan-NN-<context>.md`. Within the approved plan, build through to the end without stopping to ask whether to go on; stop only for a blocker, a departure from the plan or something only the user can give. When done, invoke `/polyrepo:verify` with the Skill tool: it runs the tests, the checks and the review, and stops for the lessons and before any push.

## If something fails
| What happened | Do this |
|---|---|
| `polyrepo gate: plan not approved yet` | Stop editing. Finish intent, spec and plan, show the summary, ask for `/polyrepo:approve`. |
| `… builds <repo> in its worktree` | Run `task.py worktree` if `.worktrees/<id>/` is missing, and make the change there. |
| `… is outside the approved plan scope` | Add the repo and the reason to `plan.md`; ask for re-approval. Don't route the change through another repo. |
| `… belongs to another team's workspace` | Don't edit it. Name the change in the plan as a dependency on that team (not a criterion); they make it. |
| Reading a peer team's hub is refused: outside the working directories | Its facts come from `query.py` (`/polyrepo:ask`), with no prompt. For its pages, ask the user to start Claude with `--add-dir <peer hub>` or list it in `permissions.additionalDirectories`. |
| An extension listed at the top is `not loaded this session` | Run `workspace.py link-extensions` yourself and ask the user to start a new session; say in the summary it hasn't run. |
| `… is the worktree of task <id>` | Edit the active task's worktree; the user resumes the other task if they want it. |
| `… changed after it was approved` | Show the user what changed in intent, spec or plan and ask them to approve again. |
| `/polyrepo:approve` refused: a missing file | Write it, ask again. |
| `/polyrepo:approve` refused: no or unreadable criteria | Write each as `- AC-n: <outcome>` (a note may follow the id: `- AC-4 (PR review): ...`), with how it is proven. |
| The task is no longer wanted | `task.py drop --reason "..."` (`--id <id>` for a closed one whose PRs won't merge); its files stay as a record. |
| A second task while one is in progress | `task.py new` parks the first. Suggest the user resumes it later in a new session: the hub carries the context. |
| A hub fact turns out wrong | Trust the code, tell the user, suggest `/polyrepo:refresh <repo>`, and propose the lesson. |
