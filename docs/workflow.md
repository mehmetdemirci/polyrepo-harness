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
| **Review** | An independent `reviewer` subagent reads the change (goal, bugs, security, contracts, scope, nothing added that the spec or plan doesn't call for); then `task.py close` | **Stop.** No close until [done](#what-done-means): criteria met with evidence, tests and required checks passing, an approving verdict, all for the code as it is now | `review.json`, written only by a `SubagentStop` hook (or your `/polyrepo:override-review`); `task.py close` |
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
  - the scope is empty or names an unknown repo, another team's repo (`<team>:<repo>`) or one not cloned here, or a repo in scope has no test command;
  - a required extension's folder is missing from `hub/skills/`.

  Open questions and `[TBD]`s don't stop it: the approval message names the files that still have them, and the decision is yours.
- **Lapses on change.** If intent, spec or plan changes (their front matter too, but for the `repos:` line approval writes into `plan.md`), the hash no longer matches and you approve again; so does a fix after a reopen that needs more than the plan says (the agent updates `plan.md`). `task.py status` counts approvals, and as rework those that followed a change to intent, spec or plan.
- **Plan versions.** Once a changed plan is approved again, each approved version is kept in `plans/`: `plan-01-initial.md`, then `plan-NN-<context>.md`, named after the PR review that reopened it when there was one. A plan approved once needs no copy.
- **Bound to one task.** Copied into another task's folder an approval counts for nothing; once the task is closed it is spent.
- **Without the hooks.** In a session where they aren't loaded you still type `/polyrepo:approve`: no hook records it, so the skill your command starts, which the model can't start itself, runs `task.py approve` and records `via: skill`, and tells you the plan gate isn't running either until the hooks load. Outside a session (a CI job, a script), `task.py approve` is recorded as `via: terminal`.
- **What the agent can't do.** The plan gate keeps it from running or scheduling your approval and from writing the records: [the forms it checks](gate.md#records-and-your-approval).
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

A hook runs before Claude's file tools and shell commands. It blocks a write to a service repo without an active task, outside the approved plan's scope or the task's worktree, or after close; keeps the file tools off polyrepo's records and out of another team's workspace; holds pushes and PRs until close, and then lets through only the code close saw; and guards the knowledge repo, its records and git in the hub. Shell writes to code are caught by git at close, not by the hook. It is a guardrail, not a sandbox: its shell checks read plain commands only. Every check, the forms it reads and the classes outside it by design: [the plan gate](gate.md) and its [limits](gate.md#limits).

## Team extensions

A team adds its own steps and rules in `hub/skills/`, so everyone who uses the hub gets them:
- **A skill named `<step>-<what>`** runs during that step: `verify-*` in `/polyrepo:verify` (`verify-secrets`), `task-*` before the plan goes to approval, and `init-*`, `refresh-*` and `curate-*` at the end of those. Ask the agent to add one: `workspace.py add-extension <folder>` copies it into the hub and links it into the workspace's `.claude/skills/`, where Claude Code loads it.
- **Required or optional, as you choose.** `--required --command "<cmd>"` makes it a check that close enforces (above); without it, it runs and its result goes into `verify.md` › Checks. Adding never makes a required check optional or changes its command; only you can, by editing `polyrepo.json`, which the gate protects while it is on. Approval prints each required check's command, and refuses while a required extension's folder is missing. The extension's own files in `hub/skills/` are hub files like any other: review changes to them in the knowledge repo's PRs.
- **A rule** (`RULE.md`) is added to `rules.md` between markers, so every task that changes code, and the reviewer, read it. It counts toward the 100-line budget of `rules.md`, and `/polyrepo:curate prune` leaves it alone.
- **Removing one** is yours: delete `hub/skills/<name>` and its `.claude/skills/<name>` link, the marked block in `rules.md` for a rule, and its entry in `polyrepo.json` `extensions`.

The [ticketing](../examples/ticketing/polyrepo/README.md#the-teams-extensions) and [loyalty](../examples/loyalty/README.md#the-knowledge-repo) hubs have their teams' extensions, each with what it needs.

## New repos (greenfield)

A task can create a repo, in an existing system or in a new one (`/polyrepo:init` in an empty folder sets up the hub, and the first task plans the repos). In Plan, the agent registers it with `workspace.py set-repo <name> --planned --role "..." --test "<cmd>"`, lists it in `repos:`, and writes `hub/services/<name>.md` with `status: planned`. From then on it is gated and scoped like the others, before its folder exists. In Build the agent creates the folder in place (a new repo has nothing to branch a worktree from) and runs `git init`; `task.py run` and the checks work once it exists. After the merge, `/polyrepo:refresh` analyses the new repo and replaces the planned page. In a new system, run `/polyrepo:init` again after the first merge instead: it maps the new repos and writes the system overview, keeping the hub's other files.

## Worktrees

A task builds in its own git worktrees, so your checkouts stay as they are and tasks stay apart.
- **Where.** `task.py worktree` (run first in Build) makes `.worktrees/<id>/`, the task's view of the workspace: each scoped repo as a worktree on branch `polyrepo/<id>`, every other repo and folder linked but the knowledge repo, and the loose files at the root copied but the `CLAUDE.md` and `AGENTS.md` that load the hub. Uncommitted changes in a checkout stay there. In a monorepo the task's units share one worktree of the knowledge repo, `.worktrees/<id>/polyrepo/`, on the same branch; the hub's copy in it is read-only to the file tools ([the gate](gate.md#what-it-checks)), since task files are written in the main checkout.
- **Pull first.** Each worktree starts from the repo's base branch, and `task.py worktree` prints that commit. Update each repo's base branch before a task, after a merge too, or the next task builds on the old code: pull while the checkout is on it, or fetch and fast-forward it (`git fetch origin develop:develop`); a task starts from the local branch, else from `origin/<branch>` as last fetched. The base is asked once per repo: `/polyrepo:init` asks for every repo in one question, and a repo still without one is asked at its first task, its worktree refused until then. Name one branch for all (`develop`, say) or one per repo; the agent records each answer, the default branch too, as the repo's base (`workspace.py set-repo <repo> --base-branch <branch>`, in `hub/polyrepo.json`, so the team shares it and nobody is asked again). From then on its tasks start from that branch, whatever the checkout is on, never from a feature branch a checkout happens to be on (`--base-branch ""` clears it, and the next task asks again; `workspace.py doctor` notes a base that isn't fetched here). For one task from another branch, tell the agent: it runs `task.py worktree --from <branch>` (`--from <repo>=<branch>` per repo). Close names the branch each worktree started from as the one its PRs go against. `task.py worktree` names a checkout that is behind its upstream as last fetched, and `task.py close` names a scoped repo whose upstream has commits the task's branch lacks. None of them notices commits you haven't fetched: `task.py` never fetches, and `/polyrepo:status` compares pages with your checkouts, not the remote.
- **Bound to it.** The gate allows the task's writes only there. Test runs, required checks, the review and close all fingerprint the worktree's code. A workspace check runs in the view, with `{root}` pointing at it, so an e2e suite sees the task's code and the other repos as they are. The knowledge repo isn't in the view in setups 2 and 3: a check reads a file of it as `{hub}/../<file>`, as the ticketing demo's e2e check does with its compose file, built from `{root}`.
- **Tasks stay apart.** A parked task keeps its worktrees; another task can't write in them. Only `task.py` makes and removes the folders, links and copied files around the worktrees, and it refuses a `.worktrees` that is a link.
- **Release.** The PRs are made from the branch: commit in the worktree, push `polyrepo/<id>` and open the PR, only after close ([pushes](gate.md#what-it-checks)). After close the agent commits and pushes on your yes, with the texts in the task README › Release, or you do. `task.py merged` (and `drop`) removes the clean worktrees and keeps the branch; a worktree with uncommitted changes stays until you remove it.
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
- A lesson that a rule in `rules.md`, or in the section its service page target names (Gotchas by default), already says (matched by words: nearly all of the lesson's words in one rule, with a word's plain endings, a dotted name's parts and the words that frame a lesson ("when a task …") aside, a "not" or "never" in both or neither, and not "before" in one and "after" in the other (or a few such pairs); a rule's why and consequence count for the words; a rule worded differently isn't found, and the agent checks that the one named does say it) is recorded all the same, and `learn.py` names the rule: it was in place and the mistake happened anyway, so the agent proposes a sharper wording or a check that enforces it, rather than one more rule; once written, that is the lesson's promotion.

**Prune** with `/polyrepo:curate prune`, or at a task's close, where curate goes on to prune once the lessons are recorded. `learn.py check` lists the candidates, and the session start says "Curate due" when there are any:
- a hub file over budget (`CLAUDE.md` 30 lines, which every session loads, `AGENTS.md` 60, `rules.md` 100, a service page 120);
- promoted rows in `learnings.md` (rejected rows stay, so a rejected lesson can't be proposed again);
- one lesson id on two rows (two branches each gave it);
- a lesson seen twice and not yet promoted;
- a citation in `rules.md`, `system/` or a service page of a file the code no longer has, or of a line past its end (build output the repo ignores is skipped; `learnings.md` keeps its evidence as it was).

Each removal comes with a reason: obsolete, redundant, absorbed by the model, done, or too long. Approved items are deleted in place; git keeps the history. Every task that changes code reads every line in `rules.md`, so a rule that never fires has a cost. After a new model version, run a prune too: a rule written for an older model may now only repeat what the model does anyway (absorbed by the model; [why](concepts.md#design-choices)).

Next: [the FAQ](faq.md), then [a real run](demo-run/) from request to merge.
