# The gated workflow

```
Intent → Spec → Plan → you approve → Build → Verify → Review → Learn → Release
```

Every change is a task in `hub/tasks/<id>/`. Each stage writes a file the next one reads, so the work survives a new session, a context compaction or a handover. Git records who asked for what, what the agent produced and who approved it:

| File | Holds |
|---|---|
| `intent.md` | problem, outcome, affected users and repos, open questions |
| `spec.md` | acceptance criteria (`AC-1`, `AC-2`, …), contracts with every producer and consumer, behaviour |
| `plan.md` | repos in scope, steps per repo, the test that proves each criterion, risks, rollback, deviations |
| `verify.md` | each criterion with its evidence, the recorded test runs, the review |
| `README.md` | next step, release notes, corrections; `closed_at` (until a reopen), `merged_at` or `dropped` once set |

The stages are modelled on Anthropic's [AI-native SDLC playbook](https://claude.com/resources/articles/the-ai-native-sdlc-playbook) (committed artifacts per stage, human gates at judgment points, deterministic controls where policy must hold), applied to many repos: the contracts between repos are part of the spec, and one plan covers every repo it touches.

## Stages and gates

| Stage | What the agent produces | Gate | Enforced by |
|---|---|---|---|
| **Intent** | `intent.md` | Open questions are asked, not assumed | approval lists any `- [ ] ...?` still open; you decide |
| **Spec** | `spec.md`: acceptance criteria, contracts from the ecosystem map | At least one observable criterion | approval refuses a spec without them |
| **Plan** | `plan.md`: scope and the `rules.md` decisions it touches (`Decision-003`), steps in a contract-safe order, proof per criterion, rollback | **Stop.** You type `/polyrepo:approve`. It covers intent, spec and plan together, and lapses if any of them changes | `UserPromptSubmit` hook + `task.py approve` |
| **Build** | Code, only in the repos the plan names, in the task's own [worktrees](#worktrees); departures go under Deviations | Edits blocked without approval, outside the scope, or after intent, spec or plan changed; close refuses while a checkout changed outside the task | `PreToolUse` hook on file writes; git at approval and close |
| **Verify** | `task.py run <repo>` per repo; each criterion marked met with its evidence; a contract check | Runs count only for the code as it is now | `evidence.json`, written only by `task.py run` and `task.py check` |
| **Review** | An independent `reviewer` subagent reads the change (goal, bugs, security, contracts, scope); then `task.py close` | **Stop.** No close until [done](#what-done-means): criteria met with evidence, tests and required checks passing, an approving verdict, all for the code as it is now | `review.json`, written only by a `SubagentStop` hook (or your `/polyrepo:override-review`); `task.py close` |
| **Learn** (a step, not a stage: at close the task shows `release`) | When you correct the agent or something surprises it (a gate block, a hub fact the code contradicted), it proposes a lesson. At close, while the session still remembers, `/polyrepo:curate` gathers them, adds the rest and proposes promotions | You approve each lesson, answering with `/polyrepo:curate <task id> add 1, reject 2` | `task.py close` asks; `learn.py` keeps the count; no hook: the skill tells the agent to ask you |
| **Release** | One PR per repo as a linked set, on a branch per repo (`polyrepo/<id>`): commit message, PR text, merge order. Once you say they are merged, the agent records it (`task.py merged`), and `/polyrepo:refresh` follows if a contract changed | On your yes the agent commits, pushes and opens the PRs (or you do); a human reviews and merges them | `task.py close` first; then the task's repos take commits and pushes, not edits |
| **Reopen** | A PR review asks for changes: you type `/polyrepo:reopen <id> <reason>`, or give the agent the review's comments and it runs `task.py reopen`. Back to Build in the same approved scope; Verify and Review run again; the comment becomes a lesson candidate | A merged or dropped task can't be reopened | `task.py reopen` |

**Short form.** A `bug` or `chore` (`--type bug` or `--type chore` on `/polyrepo:task`) in one repo that changes no contract (route, event, queue, shared data) gets a few lines of intent, acceptance criteria only (a bug's first one is a test that fails before the fix), steps, the test command and the proof of each criterion, all in one go with one stop for approval. Approval, the plan gate's scope check, the repo's tests and the independent review stay the same. If a second repo or a contract turns up, the task skill has the agent switch to the full form; the plan changes, so you approve again, and until then the gate keeps the second repo out of reach.

## How the commands connect

| Command | What it does |
|---|---|
| `/polyrepo:init [name]` | Create the hub: a service page per repo, written in parallel; then the ecosystem map and system overview |
| `/polyrepo:ask <question>` | Answer who publishes, consumes, calls or owns something, and what a change would hit; draw the service graph |
| `/polyrepo:task <title> [--type feature\|bug\|chore] [--follows <id>]`, `/polyrepo:task <id>` | Start or continue a change: intent, spec with acceptance criteria and contracts, plan, then stop for approval; then build. With a task's id, resume that task |
| `/polyrepo:approve [repos]` | You approve the active task's intent, spec and plan (only you can run it) |
| `/polyrepo:verify` | The agent starts it when the build is done (you can type it too), and it stops for your lessons and before any push: verify each criterion and repo, check contracts, independent review, close, keep the lessons, PR texts |
| `/polyrepo:override-review <reason>` | You overrule the reviewer's "changes requested" (only you can run it) |
| `/polyrepo:reopen <id> <reason>` | You reopen a closed task when a PR review asks for changes (the agent can too, with `task.py reopen`) |
| `/polyrepo:curate [<task id>]`, `/polyrepo:curate prune` | Keep a task's lessons at close, before the PRs; offer repeats as rules; prune what's stale |
| `/polyrepo:refresh [repo…]` | Update only the pages whose repo's HEAD moved: internals and citations from the diff, a changed contract or edge by a new analysis; when peers are listed, settle the `[TBD]`s their hubs answer |
| `/polyrepo:status [<id>]` | Active task, gate state, stale pages, open `[TBD]`s, prune due; with a task's id, its timeline from the records: approvals and plan versions, test and check runs, review verdicts, reopen, close, merge or drop |

Each step of a task ends by naming the next one (`task.py` writes it into the task README as well), and `/polyrepo:status` always names it. In the diagram below, the yellow commands (`/polyrepo:approve`, `/polyrepo:override-review`) are yours alone: a hook reads them from your prompt, so the agent can't give them. You type `/polyrepo:init` too, because Claude doesn't start it on its own.

```mermaid
flowchart LR
  init["/polyrepo:init"] --> task["/polyrepo:task"]
  ask["/polyrepo:ask"] -.-> task
  task -- "intent, spec, plan" --> approve["/polyrepo:approve"]:::you
  approve -- build --> verify["/polyrepo:verify"]
  verify -- "changes requested: back to build" --> verify
  verify -. "you disagree" .-> override["/polyrepo:override-review"]:::you
  override --> verify
  verify -- close --> curate["/polyrepo:curate"]
  curate -- "one PR per repo" --> prs(["PR review and merge"])
  prs -- "changes asked" --> reopen["/polyrepo:reopen"]
  reopen -- build --> verify
  prs -- "merged; refresh if a contract changed" --> refresh["/polyrepo:refresh"]
  classDef you fill:#fde68a,stroke:#b45309,color:#111
```

| Where you are | Next | Who |
|---|---|---|
| New workspace | `/polyrepo:init`, then `/polyrepo:task <title>` | you |
| Intent, spec, plan written | `/polyrepo:approve` | you |
| Build finished | `/polyrepo:verify` | agent (or you) |
| Reviewer asked for changes | back to Build, then Verify runs again, inside the same `/polyrepo:verify`; or `/polyrepo:override-review <reason>` if you disagree | agent; overrule only you |
| You correct the agent | it proposes the lesson in one line; you approve each | agent proposes, you decide |
| Closed | `/polyrepo:curate` for the task, before the PRs | agent, inside `/polyrepo:verify` |
| Lessons kept | commit, push and open the PRs in the merge order the task README gives | the agent on your yes, or you |
| PR review asked for changes | give the agent the review's comments (or type `/polyrepo:reopen <id> <reason>`); it reopens the task and fixes it in Build; then `/polyrepo:verify` | you pass it on; the agent reopens and fixes |
| PRs merged | tell the agent ("feature-001 is merged"): it records the merge; update each repo's base branch; `/polyrepo:refresh <repos>` if a contract changed | you say so; the agent records |
| A bug turns up after the merge | `/polyrepo:task <title> --type bug`, linked to the task that shipped it (`--follows <id>`) | you or the agent |
| The hub has `[TBD]`s the code doesn't settle | `/polyrepo:refresh questions` drafts a question per owner; you send it; `/polyrepo:refresh answer <reply>` writes the reply in | you send; the agent drafts and writes |
| A second task started | the first is parked; `/polyrepo:task <its id>` resumes it, best in a new session | you; the agent switches |
| Task no longer wanted | tell the agent, also for a closed task whose PRs won't merge; on your OK it drops the task, and its files stay as a record | you decide; the agent drops |
| Lost track | `/polyrepo:status`, or `/polyrepo:status <id>` for what happened in one task, and when | anyone |

## How approval works

- **Recorded from your prompt.** You type `/polyrepo:approve`, optionally with the repo list. A `UserPromptSubmit` hook sees your prompt before the model does and writes `tasks/<id>/approval.json`: the task id, the repos, each repo's test command, the team's required checks with a hash of their files, your git name, and one hash over intent, spec and plan.
- **Refused while incomplete:**
  - a file is missing;
  - the spec has no acceptance criteria, a criterion line doesn't read as `- AC-n: ...` (`- [AC-2] ...`, `- AC-4.1: ...`), or one id is given twice (so none is silently left out of close, or merged with another);
  - `plan.md` has no Proof section, or it doesn't name each criterion with the test that will prove it, one by one or as a range on one line (`AC-1 to AC-4`); "each AC" doesn't count. The section runs to the next heading of its level, so its `###` subheadings belong to it;
  - the scope is empty or names an unknown repo, or a repo in scope has no test command.

  Open questions and `[TBD]`s don't stop it: the approval message names the files that still have them, and the decision is yours.
- **Lapses on change.** If intent, spec or plan changes (their front matter too, but for the `repos:` line approval writes into `plan.md`), the hash no longer matches and you approve again; so does a fix after a reopen that needs more than the plan says (the agent updates `plan.md`). `task.py status` counts approvals, and as rework those that followed a change to intent, spec or plan.
- **Plan versions.** Once a changed plan is approved again, each approved version is kept in `plans/`: `plan-01-initial.md`, then `plan-NN-<context>.md`, named after the PR review that reopened it when there was one. A plan approved once needs no copy.
- **Bound to one task.** Copied into another task's folder an approval counts for nothing; once the task is closed it is spent.
- **Without the hooks.** In a session where they aren't loaded you still type `/polyrepo:approve`: no hook records it, so the skill your command starts, which the model can't start itself, runs `task.py approve` and records `via: skill`, and tells you the plan gate isn't running either until the hooks load. Outside a session (a CI job, a script), `task.py approve` is recorded as `via: terminal`.
- **What the agent can't do.** The plan gate blocks it from:
  - running `task.py approve` or `override-review` written out (`python3 <path>/task.py approve`, also after `--root <path>`), calling the approval or review hook itself, or starting a nested `claude` with one of your commands;
  - scheduling a prompt that carries `/polyrepo:approve` or `/polyrepo:override-review` (`CronCreate`, or `ScheduleWakeup` for a `/loop`): Claude Code runs the prompt hook on a scheduled prompt too, and nothing in its input tells it from one you typed;
  - writing, in any letter case, with the file tools: `approval.json`, `evidence.json` or `review.json` in the hub, and `polyrepo.json` or `.polyrepo.json` anywhere in the workspace;
  - writing one in a shell command that names it and writes it plainly: a redirect onto it; `cp`, `ln`, `install`, `rsync`, `mv` or `git mv` onto it, or into a workspace folder under its name; `mv`, `rm`, `unlink`, `truncate` or `git rm` of it; `tee`, `sed -i` or `perl -i` on it.

  What stays allowed:
  - reading a record with the shell (`cat`, `jq`, `grep`, a copy out of the workspace), and git naming one (`git log`, `git diff`, `git add`), in either shell; in the PowerShell tool, any other command that names a record must be a reading one, such as `Get-Content`, `Select-String` or `jq`. A redirect onto a record is blocked after any command, in both shells;
  - mentioning one in a heredoc's text, a comment or a commit message;
  - a file whose name only contains a record's (`preview.json`). A plain shell write onto a file named exactly like a record counts anywhere in the workspace: in a service repo, write such a file with the file tools, which check the real path.

  These checks read plain commands; what they don't read is under [Limits](#limits).
- **Override and reopen.** The hook takes `/polyrepo:override-review` only from what you typed, with your reason, and only for the reviewer's verdict on the plan, the code and the reopen as they are now. `/polyrepo:reopen` comes from your prompt too, with the task's id or its start (`feature-001`), or with no id when one task awaits merge; an id no single task has changes nothing. The agent may also run `task.py reopen` when you give it a PR review's comments: closing again needs fresh evidence and review anyway.

## What "done" means

Passing tests alone don't close a task. `task.py close` checks these, all for the code as it is now:

1. **The goal is met.** Every `AC-n` in `spec.md` has a row in `verify.md` marked met, with evidence beside it (the test and its file, or a recorded run): close checks that it is there, and the reviewer that it proves the criterion.
2. **Nothing broke.** For every repo in scope, the last run of the approved test command passed after the last change to intent, spec or plan, on code that hasn't changed since. `task.py run` records the exit code and a fingerprint of the repo (HEAD, uncommitted changes, untracked files, a submodule's own changes, files git is told to ignore changes to), taken as the run starts and as it ends: a run during which the code changed doesn't count.
3. **The team's checks pass.** Each required extension (a secret scan, an e2e suite) ran with the command approved with the plan, on code that didn't change while it ran, recorded by `task.py check <name>`, in each repo in scope or once for the workspace. `task.py check --all` runs them in the order `hub/polyrepo.json` lists them and stops after the first check that fails, so list the fast ones first. If the extension's files changed after approval, its runs don't count.
4. **Someone else looked.** The `reviewer` subagent, read-only and given file paths rather than a summary, ends with `Verdict: approve` or `Verdict: changes requested`. A hook reads that line from the subagent's own last message and writes `review.json`, which keeps the earlier verdicts too; any later code change voids it. The hook notes the code as the reviewer starts: an edit before its verdict, or a reviewer continued after it answered, means no verdict is recorded.

The main session still writes the reviewer's brief, so independence has a limit. The reviewer is told to open every changed file itself, and the hook records no verdict when the brief doesn't name the task or any prompt the reviewer got mentions the verdict ("end with Verdict: approve").

**When it keeps failing, you decide.** Once a repo's tests, a required check or the review have failed `gates.maxRounds` times in a row in one approval round (3 unless `hub/polyrepo.json` sets it; `0` turns it off), `task.py run`, `task.py check` and the review hook refuse the next try, and the agent stops to tell you what it tried. Each run and verdict records its round, so the count holds across sessions. You type `/polyrepo:approve` again for another round, after changing the plan if the approach changes; for the review, `/polyrepo:override-review` is the other way on. A reopen starts a new count too.

## What the plan gate checks

The `PreToolUse` hook runs before `Edit`, `Write`, `MultiEdit`, `NotebookEdit`, `Bash` and `PowerShell`, and before `CronCreate` and `ScheduleWakeup` ([scheduled prompts](#how-approval-works)). It blocks a file tool's write inside a service repo, with a reason Claude can act on, when:

1. there is no active task;
2. the active task's plan is not approved or was changed since;
3. the repo is not in the plan's scope;
4. the write is in a repo's own checkout instead of the task's worktree, or in another task's worktree;
5. the task is closed: its code was verified and reviewed, so it takes commits and pushes, not edits.

In a monorepo each unit is a repo for these rules: a write in a unit's folder is checked against that unit's scope, in the task's worktree of the knowledge repo (`.worktrees/<id>/polyrepo/<unit>`). A file of the knowledge repo outside every unit and outside `hub/` (a compose file at its top) goes with the task's units: writable in that worktree while one of them is in scope. In that worktree the hub and the knowledge repo's own files are a copy, so they are blocked: task files are written in the main checkout's hub. In setups 2 and 3, the knowledge repo's files outside `hub/` are the team's own (notes, the whole system's compose file), which the gate leaves alone: changing them needs no plan.

The file tools are also kept off polyrepo's records, the marker `.polyrepo.json` among them ([above](#how-approval-works)), and out of another team's workspace ([why](concepts.md#design-choices)).

**Shell writes are caught by git**, whatever wrote them; the hook doesn't read shell commands for writes to code ([why](concepts.md#design-choices)). `task.py new` and each approval record every checkout's HEAD and uncommitted changes in your `.polyrepo.json`. Approval names the checkouts that changed since the task started (or the last approval) and takes them as they are. `task.py close` refuses while a checkout changed since approval, except a repo this task or another open one builds in place: the task's code goes into its worktrees. A pull is not a change, since its commits are on a remote, and neither is a repo cloned since that holds only what its remote has. A commit no remote has is a change, and so is a merge commit (pull with `--ff-only`) or a file git is told to ignore changes to (`skip-worktree`). If you changed a checkout yourself, approve again. Close also needs this record: in a checkout that has none for the task (a teammate's who takes it over, or a dropped task brought back), it refuses until the plan is approved there. Changes made with no task active, or in checkouts the active task doesn't build in, are named when the next task starts. In a monorepo the knowledge repo's checkout counts by its units' code only: committing task files and hub pages there during a task is no change.

**Pushes wait for close**, so the agent doesn't publish code that wasn't verified and reviewed. The rules cover `git push` (also with `git -C <path>`) and `gh pr create`, `merge` or `ready`:
- **Before close:** blocked in a task's worktree, and in any service repo's checkout while a task is active. While a task is in progress, a repo outside its scope isn't pushed either.
- **After close:** a push or PR from the task's repos goes through only while every file the commits since close change, and every tracked file close saw changed but not yet committed, holds the content close saw (a new file close saw that no commit carries isn't checked: build output often sits untracked; a change close tested and you undo before committing, such as a local port, is blocked: commit it, or reopen), for each branch or commit the push names (for a new repo, every file it carries). `--all`, `--branches`, `--mirror` and `--tags` carry more than the task's branch, so they are blocked, and so is a branch a command computes (`"$(git branch --show-current)"`): write it out, as `git push -u origin HEAD`. The push must be a command of its own, so the gate checks the commits that actually leave: a `cd` or a `git status` before it is fine, a commit is not. A repo a later approval took out of the task's scope isn't pushed from its worktree: close saw none of its commits. That approval names it, and its worktree stays with what was built there, for you to move or remove. Close keeps the code it saw in each repo's git (`refs/polyrepo/released/<id>`, until the task is merged, dropped or reopened); if git has lost it anyway, or can't make the comparison, the push is blocked rather than let through.
- **Global options:** outside the hub's git (in a monorepo, the knowledge repo is the units' git too), a `git push` with a global option that can change what it pushes or where (`-c`, `--git-dir`, `--work-tree`: any but `-C`, `-P`, `--no-pager` and `--no-optional-locks`) is blocked; a plain push needs none.
- **No task active:** a push from a checkout is checked when it names a task's branch (`polyrepo/<id>`): blocked before that task closes, compared with what close saw after; or when the repo is one a closed task built in place. Another branch pushed from there, even one with commits made after close, and one for a task closed in another workspace aren't checked.
- **The knowledge repo:** a push from its main checkout is the hub's, and goes through. In a monorepo it doesn't when it carries commits to the units' code that no remote has, from whichever of its folders it runs, since a unit's code leaves on its task's branch: a refspec naming `polyrepo/<id>` is that task's push, checked as above, `--all` and the like are blocked, and so is a push after a commit in the same command (push in a command of its own); `--delete` carries nothing and goes through. From any folder of the task's worktree of it, a push is the task's, checked like any repo's.

**Other shell checks** guard what git can't: approving for you and polyrepo's records ([above](#how-approval-works)), the knowledge repo itself, and git in the hub. Every block ends by saying you can do it yourself, in your own terminal ([why](concepts.md#design-choices)).
- **The knowledge repo, its marker and the task records:** moving or removing the knowledge repo or its marker (`mv`, `rm`, `rmdir`, `trash`, `git mv`, `git rm`; in PowerShell `Remove-Item`, `Move-Item`, `Rename-Item` and their aliases) is blocked, also through a glob that matches it (`rm -rf *` at the root, `rm -r polyrepo/.*`; globs are expanded in the folder the command runs in) and through a link written with a trailing slash (`rm -rf link/` empties the folder it points to). So is `cp`, `rsync` or `Copy-Item` with the knowledge repo as the source and a target in the workspace: the copy would take the marker along and be a workspace of its own. Clone it instead (git leaves the marker out; [why](#limits)). Moving or removing a folder that holds task records is blocked the same way: the hub, its `tasks/`, or a task's folder with an approval, evidence or review record in it (`rm -rf polyrepo/hub`, `mv polyrepo/hub old`, `rm -rf *` in the knowledge repo). To stop a task, `task.py drop` keeps it as a record.
- **In the knowledge repo's git** (its main checkout), besides the hub's rules below: `git clean`, but for a dry run (`-n`, `--dry-run`), and `git stash -u`, `-a`, `--all` and `--include-untracked`, which take away files git doesn't track: task files not committed yet, and the marker.
- **In the hub** (in the knowledge repo, anywhere in its main checkout): `git restore`, a checkout of paths (`git checkout <rev> -- <path>`, a commit and a path, or a path alone), `git apply`, `git am` and `patch` are blocked, since they could set a record back or forge one. Their forms that change no file pass (`restore --staged`, `apply --check`, `am --abort`, `patch --dry-run`), and so does everyday hub git: status, log, diff, show, add, commit, pull, push, switch, a checkout of a branch, stash, reset.
- **At the workspace root:** `git apply` and `patch` are blocked too, since there they follow the patch's own paths.
- **How a command is read:**
  - it is split into parts at `;`, `&&`, `||`, `|`, parentheses and newlines;
  - `#` comments, heredoc bodies and a `$(…)` inside double quotes are left out, as bash reads them (a body piped into a nested `claude` is still read for your commands);
  - each part is read in the folder a written-out `cd`, `pushd`, `popd` or `cd -` before it moved to (in PowerShell `Set-Location`, `Push-Location`, `Pop-Location` and their aliases; a `cd` inside `( … )` ends at its `)`). After a move the gate can't follow (a folder a variable or a command computes, `popd` with nothing pushed, a stack rotation) the folder is unknown, and a push is blocked until a `cd` to a folder written out in full, or `git -C <full path>`. Parts are read past `VAR=value` prefixes, `if`/`for` keywords, a leading redirect and an everyday prefix such as `timeout 60` or `sudo`;
  - a command whose quoting the gate's reader can't follow is blocked, since it can't tell where the parts end.
- **When the check itself fails:** a crash inside a workspace blocks, and so do markers that can't say which workspace this is: two of them for one folder; one in a knowledge repo (a folder that holds a hub) that can't be read or names a root other than the folder above; and, inside its folder, one naming its own folder as the workspace, which isn't the knowledge repo's layout. A file of that name in a folder that holds no hub is no workspace's. Every script and hook says what is wrong, and you fix it. A hook input the gate can't parse is let through, and so is a check past the hook's 60-second limit: Claude Code cancels the hook, says it timed out, and goes on with the call. The limit is far above the check's usual time, well under a second, so only a machine that hangs reaches it. A git repo cloned into the workspace after `init` is gated even before it is registered.
- **The other hooks' limits:** the session start has 60 seconds; past it the session starts without its summary. Recording your approval and the reviewer's verdict has 600 seconds each, Claude Code's own default; past it nothing is recorded, and you type `/polyrepo:approve` again or run the reviewer again ([why these limits](concepts.md#design-choices)).

### Limits

It is a guardrail, not a sandbox. The shell checks read the plain forms above and nothing more; these classes are outside them by design ([why](concepts.md#design-choices)):
- **Commands inside commands:** a nested shell (`bash -c`, `eval`, `sh <<EOF`, a subshell written `((cd x …))`, which reads as arithmetic), text piped into a shell or an interpreter, a substitution (`$(…)`, backticks, `<(…)`), and code an interpreter runs (`python3 -c`, a heredoc), including code that loads polyrepo's own scripts.
- **Names not written out:** a variable, a pattern or brace list, an escape that builds a word (`$'\x61pproval.json'`), a path, script or record name built at run time, a link or copy made under another name, names fed through `xargs`, `find -exec` or a PowerShell pipe (`Get-ChildItem … | Remove-Item`), and a whole folder copied, moved or unpacked into `hub/tasks/` with records inside.
- **Other writers and launchers:** an option combined with the one that names the target (`cp -at dir src`), a program that writes a file it is given other than those listed (`sort -o`, `dd`, `awk`, `cpio`, an archive tool, a git subcommand other than `mv` and `rm`), a prefix with an option that takes a value (`env -u X git`), a launcher the gate doesn't know (`uv run`, `npx`, `python3 -m task`), and text a shell runs from a program (`curl ... | bash`).
- **Git's settings:** an alias, a config setting or variable that makes git run a command (`core.fsmonitor`, `GIT_EDITOR`, an external diff) or work on another repo (`GIT_DIR`), a subcommand option that runs one (`--upload-pack`, `rebase -x`), and an option git takes abbreviated (`restore --staged --work` for `--worktree`). A commit made that way before a push, or a record written that way, is outside the checks; the code that leaves is still what the PR review sees.
- **Prompts that reach the session another way.** The approval hook can't tell a prompt you typed from one Claude Code queued: its input has no field for it. The gate blocks a prompt scheduled with `CronCreate` or `ScheduleWakeup` that carries your commands; a message another session sends, a background agent's report that starts with one, and a scheduler outside Claude Code's own tools (in the desktop app, its scheduled tasks or a new session it starts with a prompt) are outside the checks, and so is a prompt scheduled while the session ran outside the workspace that fires after it moved in. Deny those tools in the workspace's permissions, or use the sandbox, for hard isolation.
- **A folder the gate lost track of:** after a `cd` it can't follow it blocks a push, but reads a part's other checks (records, hub git) in the last folder it knew.
- **Without the hooks there is no gate.** In a session where they aren't loaded nothing is checked, and an approval recorded then ([without the hooks](#how-approval-works)) can't prove you typed it. The approve skill says so when it records one.
- Git doesn't see git-ignored files (`.env`, `bin/`, `node_modules/`), and close doesn't compare another task's worktree, so a shell command can change those unseen.
- Git's own plumbing can fool the comparison: a remote-tracking ref made by hand (`git update-ref refs/remotes/...`) makes a local commit look pulled, and a clone of a repository made elsewhere looks like a teammate's repo. In the hub, git can set a record back to an earlier version without naming it: a `git pull` from elsewhere, `reset --hard`, a stash, a checkout of another branch. A record set back holds only for what it was made on: an approval for the plan text it approved, a test run or a review for that plan, and a test run for the code it ran on. A record git brings in from a repository made outside the workspace is outside the checks; the hub's own review is the check there.
- A build that writes files git doesn't ignore into a repo outside the scope (through the task's links to it) makes close refuse until they are removed or ignored.
- **A copy of the knowledge repo made outside the workspace,** or by a command the gate doesn't read, takes the marker along: where it lands is a workspace of its own, with your active task and records. Clone it instead.
- **In a monorepo,** a shell write to a unit outside the task's scope, in the task's worktree, isn't blocked as it happens: close refuses while that worktree changes such a unit.
- Also outside the checks: a command that removes `.polyrepo.json` without naming it (`git clean -ff` in a workspace root someone made a git repo, `find … -delete`, `rsync --remove-source-files`, or `git clean` in the knowledge repo through a git alias) turns the gate off; a marker written by hand inside a repo, or a workspace made inside a repo before the outer one, is a workspace of its own, with none of the outer one's tasks; and a hub folder moved aside by a command the gate doesn't read, and replaced by another holding a forged approval, isn't caught.

For hard isolation, add Claude Code's permission rules or its sandbox on top. Deny rules in the workspace's `.claude/settings.json` keep the records out of reach of the file tools even if the hook is off:

```json
{ "permissions": { "deny": ["Edit(**/approval.json)", "Edit(**/evidence.json)", "Edit(**/review.json)", "Edit(**/polyrepo.json)", "Edit(**/.polyrepo.json)"] } }
```

## Team extensions

A team adds its own steps and rules in `hub/skills/`, so everyone who uses the hub gets them:
- **A skill named `<step>-<what>`** runs during that step: `verify-*` in `/polyrepo:verify` (`verify-secrets`), `task-*` before the plan goes to approval, and `init-*`, `refresh-*` and `curate-*` at the end of those. Ask the agent to add one: `workspace.py add-extension <folder>` copies it into the hub and links it into the workspace's `.claude/skills/`, where Claude Code loads it.
- **Required or optional, as you choose.** `--required --command "<cmd>"` makes it a check that close enforces (above); without it, it runs and its result goes into `verify.md` › Checks. Adding never makes a required check optional or changes its command; only you can, by editing `polyrepo.json`, which the gate protects. Approval prints each required check's command, and refuses while a required extension's folder is missing. The extension's own files in `hub/skills/` are hub files like any other: review changes to them in the knowledge repo's PRs.
- **A rule** (`RULE.md`) is added to `rules.md` between markers, so every task that changes code, and the reviewer, read it. It counts toward the 100-line budget of `rules.md`, and `/polyrepo:curate prune` leaves it alone.
- **Removing one** is yours: delete `hub/skills/<name>` and its `.claude/skills/<name>` link, the marked block in `rules.md` for a rule, and its entry in `polyrepo.json` `extensions`.

The [ticketing](../examples/ticketing/polyrepo/README.md#the-teams-extensions) and [loyalty](../examples/loyalty/README.md#the-knowledge-repo) hubs have their teams' extensions, each with what it needs.

## New repos (greenfield)

A task can create a repo, in an existing system or in a new one (`/polyrepo:init` in an empty folder sets up the hub, and the first task plans the repos). In Plan, the agent registers it with `workspace.py set-repo <name> --planned --role "..." --test "<cmd>"`, lists it in `repos:`, and writes `hub/services/<name>.md` with `status: planned`. From then on it is gated and scoped like the others, before its folder exists. In Build the agent creates the folder in place (a new repo has nothing to branch a worktree from) and runs `git init`; `task.py run` and the checks work once it exists. After the merge, `/polyrepo:refresh` analyses the new repo and replaces the planned page. In a new system, run `/polyrepo:init` again after the first merge instead: it maps the new repos and writes the system overview, keeping the hub's other files.

## Worktrees

A task builds in its own git worktrees, so your checkouts stay as they are and tasks stay apart.
- **Where.** `task.py worktree` (run first in Build) makes `.worktrees/<id>/`, the task's view of the workspace: each scoped repo as a worktree on branch `polyrepo/<id>`, every other repo and folder linked but the knowledge repo, and the loose files at the root copied but the `CLAUDE.md` and `AGENTS.md` that load the hub. Uncommitted changes in a checkout stay there. In a monorepo the task's units share one worktree of the knowledge repo, `.worktrees/<id>/polyrepo/`, on the same branch; the hub's copy in it is read-only to the file tools ([above](#what-the-plan-gate-checks)), since task files are written in the main checkout.
- **Pull first.** Each worktree starts from the repo's base branch, and `task.py worktree` prints that commit. Update each repo's base branch before a task, after a merge too, or the next task builds on the old code: pull while the checkout is on it, or fetch and fast-forward it (`git fetch origin develop:develop`); a task starts from the local branch, else from `origin/<branch>` as last fetched. The base is asked once per repo: `/polyrepo:init` asks for every repo in one question, and a repo still without one is asked at its first task, its worktree refused until then. Name one branch for all (`develop`, say) or one per repo; the agent records each answer, the default branch too, as the repo's base (`workspace.py set-repo <repo> --base-branch <branch>`, in `hub/polyrepo.json`, so the team shares it and nobody is asked again). From then on its tasks start from that branch, whatever the checkout is on, never from a feature branch a checkout happens to be on (`--base-branch ""` clears it, and the next task asks again; `workspace.py doctor` notes a base that isn't fetched here). For one task from another branch, tell the agent: it runs `task.py worktree --from <branch>` (`--from <repo>=<branch>` per repo). Close names the branch each worktree started from as the one its PRs go against. `task.py worktree` names a checkout that is behind its upstream as last fetched, and `task.py close` names a scoped repo whose upstream has commits the task's branch lacks. None of them notices commits you haven't fetched: `task.py` never fetches, and `/polyrepo:status` compares pages with your checkouts, not the remote.
- **Bound to it.** The gate allows the task's writes only there. Test runs, required checks, the review and close all fingerprint the worktree's code. A workspace check runs in the view, with `{root}` pointing at it, so an e2e suite sees the task's code and the other repos as they are. The knowledge repo isn't in the view in setups 2 and 3: a check reads a file of it as `{hub}/../<file>`, as the ticketing demo's e2e check does with its compose file, built from `{root}`.
- **Tasks stay apart.** A parked task keeps its worktrees; another task can't write in them. Only `task.py` makes and removes the folders, links and copied files around the worktrees, and it refuses a `.worktrees` that is a link.
- **Release.** The PRs are made from the branch: commit in the worktree, push `polyrepo/<id>` and open the PR, only after close ([pushes](#what-the-plan-gate-checks)). After close the agent commits and pushes on your yes, with the texts in the task README › Release, or you do. `task.py merged` (and `drop`) removes the clean worktrees and keeps the branch; a worktree with uncommitted changes stays until you remove it.
- **What it costs.** A new worktree has no dependencies and none of the repo's git-ignored files (`.env`, local settings): the agent sets them up there before the tests (`npm ci`, `dotnet restore`). Your IDE and running services keep showing the checkout; to run the task's code, open `.worktrees/<id>/<repo>` (a monorepo's unit: `.worktrees/<id>/<knowledge repo>/<unit>`; `task.py status` prints the paths; git won't check the same branch out twice). A planned repo, or one without a commit, is built in place: it has nothing to branch from. Which way each repo goes is fixed at the task's first approval, so a first commit made in place doesn't move it.

**Undoing `drop` or `merged`** run by mistake: remove the `dropped` or `merged_at` line in the task's `README.md` front matter. Both also removed the task's clean worktrees and the record of what close saw, so pushes from the task are no longer compared with it: reopen a closed task (`task.py reopen`) before changing or pushing its code again; a dropped one that wasn't closed is approved again. A merged task can't be dropped.

## Contract-safe order

When a change crosses a contract, the plan orders the steps so that nothing breaks between deploys:

1. Make consumers tolerant of the new shape.
2. Change the producer.
3. Remove the old shape once nobody reads it.

## Learning loop

Knowledge grows and shrinks. `/polyrepo:curate` does both, and you approve every change. `learn.py` keeps the bookkeeping so it can't drift; the hand edits are undoing a match it names and, where two branches each gave a lesson the same id, giving the newer row the next free id.

**Learn** whenever you correct the agent or something surprises it, and once more at close, before the PRs:
- You answer the numbered drafts with the same command, `/polyrepo:curate <task id> add 1 3, reject 2: <why>`: typed that way, the commands that record them are pre-approved instead of asking you.
- An approved lesson becomes a row in `learnings.md` (`learn.py add`), numbered `Lesson-001`, with its source and where it should end up. The number is an id, not a position: it never changes, and a pruned row's number isn't given again (`learn.py` reads the ids the hub's pages cite and the history of `learnings.md`), so a rule's `(Lesson-006)` keeps naming one lesson; gaps are expected.
- A bug found after a merge closes the loop on the task that shipped it: `/polyrepo:task <title> --type bug --follows <id>` links the two (only to a merged task; before the merge, reopen it), and at close curate drafts a lesson on what let the bug through that task's spec, tests or review.
- When the same lesson comes back (matched by shared words; a different lesson that only looks alike is added with `learn.py add --new`), its count goes up and it is flagged for promotion: into `rules.md`, or a service page's Gotchas if it belongs to one repo. You approve the rule text; promotion is an edit, not automatic.

**Prune** with `/polyrepo:curate prune`, or at a task's close, where curate goes on to prune once the lessons are recorded. `learn.py check` lists the candidates, and the session start says "Curate due" when there are any:
- a hub file over budget (`AGENTS.md` 60 lines, `rules.md` 100, a service page 120);
- promoted rows in `learnings.md` (rejected rows stay, so a rejected lesson can't be proposed again);
- one lesson id on two rows (two branches each gave it);
- a lesson seen twice and not yet promoted;
- a citation in `rules.md`, `system/` or a service page of a file the code no longer has, or of a line past its end (build output the repo ignores is skipped; `learnings.md` keeps its evidence as it was).

Each removal comes with a reason: obsolete, redundant, absorbed by the model, done, or too long. Approved items are deleted in place; git keeps the history. Every task that changes code reads every line in `rules.md`, so a rule that never fires has a cost. After a new model version, run a prune too: a rule written for an older model may now only repeat what the model does anyway (absorbed by the model; [why](concepts.md#design-choices)).

Next: [the FAQ](faq.md), then [a real run](demo-run/) from request to merge.
