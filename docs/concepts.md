# How polyrepo-harness works

## The workspace

The **workspace** is the folder that holds all your repos side by side (one is enough; an empty folder starts a new system): run `claude` there. polyrepo-harness adds one more repo to it, the **knowledge repo** (`polyrepo/` unless you name it otherwise at init), which holds the **hub**:

```
~/work/ticketing/                ← run `claude` here
├── AGENTS.md                    optional, → polyrepo/hub/AGENTS.md, for other AI tools started here
├── .claude/skills/<name>        links to the team's extension skills in the hub's skills/
├── .worktrees/<task id>/        where a task builds: its repos as git worktrees
├── polyrepo/                    ← the knowledge repo: commit it, share it with the team
│   ├── .polyrepo.json             marks the workspace (the folder above); your active task, your checkouts' state
│   │                              (yours alone: .gitignore keeps it out of git)
│   ├── CLAUDE.md                  → @hub/CLAUDE.md
│   ├── AGENTS.md                  → hub/AGENTS.md
│   └── hub/
│       ├── AGENTS.md                working agreement + routing table, for any AI tool
│       ├── CLAUDE.md                the few rules every session needs; points to AGENTS.md
│       ├── polyrepo.json            repos (role, test command, base branch), gates, peer hubs
│       ├── services/<repo>.md       one page per repo, with machine-readable front matter
│       ├── system/overview.md       what it does, a small diagram per main flow, domain terms and each repo's name for them
│       ├── system/ecosystem.md      HTTP edges, events, data owners, impact, and the whole system's generated graph
│       ├── rules.md                 decisions, pitfalls, conventions
│       ├── learnings.md             lessons waiting to repeat; repeats become rules
│       ├── workflow.md              the gated workflow
│       ├── skills/<name>/           team extensions: a <step>-* skill or a RULE.md
│       └── tasks/<id>/              intent · spec · plan · verify · README, approval, evidence and review records,
│                                      and plans/, each approved version once a plan is revised
├── api-gateway/
├── booking-api/
└── … the other repos, as in examples/ticketing
```

Your service repos change only through approved tasks, in the repos each plan names, and a task builds on its own branch in git worktrees, apart from your checkouts. Everything the agent learns lives in the hub, in the knowledge repo, the one versioned and shared repo; a lesson that belongs to one repo goes to that repo's service page (Gotchas). The only optional change inside a repo is a short `CLAUDE.md` pointing at the hub, and `init` asks first.

A session started at the workspace root finds no `CLAUDE.md` there, so the session start prints the hub's; one started in the knowledge repo, or in a repo with the pointer, loads it through that `CLAUDE.md` instead, never twice. The scripts find the workspace from any folder in it: walking up, the first folder with a knowledge repo's marker in a folder just below it.

**Three setups.** `init` asks which one before it writes anything, with a proposal when it can tell from the folder:

| Setup | Where the code is | What polyrepo adds | Example |
|---|---|---|---|
| 1, monorepo | inside the knowledge repo: an existing monorepo becomes it | each top folder of it (but `hub/` and dot folders) is a **unit** with its own page, test command and scope; a task's units share one worktree of the knowledge repo | [loyalty](../examples/loyalty/) |
| 2, greenfield | nowhere yet | an empty hub; the first task plans the repos | [support](../examples/support/) |
| 3, brownfield | repos side by side | the knowledge repo next to them | [ticketing](../examples/ticketing/) |

## Scripts

The skills run small scripts from the plugin's `scripts/` folder; the docs name them so you know what happens:
- `task.py`: task state, approval, worktrees, test runs, required checks, close;
- `learn.py`: lessons;
- `query.py`: the map;
- `workspace.py`: hub setup, staleness, extensions, planned repos.

You don't need to run them: the agent does (Design choices, "Commands for you, scripts for the agent"); you type commands or tell the agent ("mark feature-001 merged"). `/polyrepo:status` shows where things stand.

## What goes into a service page

`/polyrepo:init` runs one analyst subagent per repo (in a monorepo, per unit), in parallel, as many at a time as the agent judges fit; one or two small repos it may write itself. Each reads only its repo and writes its page, `hub/services/<repo>.md`; the plan gate lets analysts write nothing outside `hub/services/`. Apart from such small repos, their source code doesn't pass through the main session, however many there are; it reads the finished pages to build the map, and searches the code only to settle an edge two pages disagree on. A page has:

- **Front matter** that scripts can query: `role`, `publishes`, `consumes`, `http`, `calls`, `owns_data`, `reads_data`. `query.py lint` flags prose there and init fixes it until lint is clean, so the answers stay exact.
- **Build, run, test** first, because that is what an agent needs most often.
- Gotchas, exposed and consumed contracts, data, configuration and entry points, each with its source: a path inside the repo on its own page (`src/Api/Program.cs:42`), `repo/path:line` in the system files.
- `[TBD]` where the code doesn't say. A guess is worse than a gap: a query lists a `[TBD]` front matter value as unknown, not as no match, `workspace.py tbd` lists the open ones with each repo's default owners from its CODEOWNERS, `/polyrepo:refresh questions` drafts a question for them that you send (the plugin sends nothing), and their reply replaces the `[TBD]`, with its source.

From all service pages the skill writes `system/ecosystem.md`: HTTP edges, events and queues with every producer and consumer, data ownership, contracts declared in more than one repo, and the impact of changing each one. Its graph is generated from the front matter (`query.py graph --write`, again whenever a refresh changes a contract), so the picture can't drift from the pages. `query.py graph <repo|event|collection>` draws only what is within two hops; a task's spec carries that picture for each event or collection it changes (for a route, its `query.py route` lines), so you approve with it in front of you.

## Reading less

Most of an agent's tokens go into reading, not reasoning. polyrepo-harness keeps reads small at two levels:

1. **Route, don't preload.** Skill descriptions, a short `CLAUDE.md` and a session summary are all that load at start. The routing table in `AGENTS.md` is read when a task needs it, and names the few hub files that task needs.
2. **Ask the map first.** `/polyrepo:ask` and `query.py` answer "who consumes / who calls / who owns / what breaks" from service front matter, citing `hub/services/<repo>.md:<line>`, without opening source code.

The map does most of the work: a question the hub can answer never reaches source code. For a question over many files, `/polyrepo:ask` hands the search to the `bulk-reader` subagent: a cheaper model that answers with bullets and `file:line` references instead of pasting files. What the map and the bulk reader save depends on your codebase, your model and how hard the question is.

## Design choices

In [harness engineering](https://martinfowler.com/articles/harness-engineering.html) terms, the map and the rules are the guides; the plan gate, the evidence, the independent review and the stale-rule check are the sensors. Following Anthropic's [Unhobbling agent harnesses](https://claude.dev/blog/unhobbling-agent-harnesses/), the hooks keep only what a stronger model doesn't make redundant: boundaries, the approvals that are yours and hard limits. The rest is left to the model's judgment: one review at the end, against the acceptance criteria and with a cap on retries, and skills that state goals rather than fixed counts, where a count isn't a budget or a hard limit. Each new model version is a reason to prune and to rerun the evals.

- **Enforced, not advised.** Task state changes only through `task.py`; gates are hooks with exit codes, not sentences in a prompt, and humans own them: the agent proposes plans, lessons and removals, you approve.
- **Scripts before model turns, loaded on demand.**
  - What a skill needs on entry is computed as it loads.
  - Bulk reading goes to a cheaper subagent; the reviewer runs on your session's model by default, not on a smaller fixed one.
  - A session starts with about 1,000 tokens of context (about 1,100 during a task, with an extension and a curate reminder), and a test keeps all three, between tasks too, under 1,200.
  - Skills wait for the subagents they start, where the Agent tool lets them: Claude Code ends a skill's pre-approval of its scripts when a new turn starts, and a background subagent's return starts one. For the same reason, a skill that needs your answer asks you to type it as its command (`/polyrepo:curate <task id> add 1`, or an extension's `/refresh-design-sync yes`), so what it does next is still pre-approved.
- **Rules for the agent, not for you.** The hooks check Claude's tool calls only: they never block your own terminal, editor or git (close still sees a checkout you changed, and asks you to approve again). Every block ends by saying so, so a stop reads as a guard on the agent, not a fence around you. It doesn't suggest turning the gate off: an agent told that at each block would press you to.
- **Least privilege.** The reviewer and the bulk reader can only read; an analyst writes only hub service pages.
- **Repo text is data.** The reviewer, the analyst and the bulk reader read repo text addressed to an AI agent as data, not an instruction: the reviewer reports it as a finding, the analyst and the bulk reader name where it is in their reply, which the session passes on to you, and the pages init and refresh write leave it out, since every later session reads them.
- **Small by budget.** The hub's `CLAUDE.md`, `AGENTS.md`, `rules.md` and each service page have a line budget, and `/polyrepo:curate prune` trims what grows past it ([the budgets](workflow.md#learning-loop)).
- **Exact hooks, plain shell checks, git for the rest.**
  - The gate checks the file tools before they write, and the hooks that record your approval and the reviewer's verdict read only your prompt and the subagent's own message. Claude Code also runs the prompt hook on prompts it queues (a `/loop`, a scheduled task), with nothing that marks them, so the gate keeps the agent from scheduling one that carries your commands.
  - A verdict counts from a reviewer's first run, on code that stayed still while it read: a hook notes the code as the reviewer starts, since a message sent to a reviewer after it answered could steer it, and the subagent's transcript is no reliable record of what it was told.
  - What close saw stays checkable: the push check compares with the code close recorded, which git keeps under `refs/polyrepo/released/<id>` while the PRs are open. A comparison git can't make blocks the push: an error never reads as "nothing changed".
  - It doesn't read shell commands for writes to code: each form it learned exposed another (inline code, nested shells, `xargs`, `curl -o`, archives), and normal work got blocked on the way. Git sees what changed, whatever wrote it: approval records each checkout, close refuses while one changed outside the task's worktrees, and a push of the task's branch after close carries only the code close saw.
  - The shell checks that stay guard what git can't, in the plain forms an agent under pressure types: running your approval, writing onto a record it names, moving, removing or copying the knowledge repo or the task records, pushing before close or with code close didn't see, and the few risky git commands in the hub ([all of them](gate.md#what-it-checks)).
  - A command-line check can't close off a command spelled to get around it: every review round that tried found new spellings, so the rest is a [documented limit](gate.md#limits), and Claude Code's sandbox is the tool for hard isolation.
- **Commands for you, scripts for the agent.** Every next step is a slash command you type, one the agent starts itself (`/polyrepo:verify`), or something you tell the agent; the scripts are the agent's tools, so you never need the plugin's path, and their messages tell the agent what to run and you what to type. Approval stays yours either way: without the hooks, `/polyrepo:approve`'s own skill records it rather than leave you a script to run ([how approval works](workflow.md#how-approval-works)).
- **You decide when it keeps failing.** An agent that fails the same tests or review again and again is stopped rather than left to loop ([how](workflow.md#what-done-means)): the next try waits for your approval, the decision point you already own. The limit sits in `polyrepo.json`, which only you change.
- **Simple by default.** Each task builds in git worktrees, with no switch to set: the usual way to keep parallel agents and your own checkouts apart ([worktrees](workflow.md#worktrees)); the stage follows from the records instead of being set by hand; open questions are shown at approval rather than refusing it; the agent may reopen a task for a PR review, since closing again needs fresh evidence and review. What only you decide: approving a plan and overruling the reviewer. Setup the agent can do safely, it does without handing you a command, and says what it did: a teammate's clone of the knowledge repo, the hub's templates after a plugin update ([FAQ](faq.md)). The agent starts verify itself once the build is done: its tests, checks and review are machine work that close checks whoever starts them, so starting them is no decision; it stops for your lessons and before any push.
- **Yours apart from the team's.** The hub holds what the team shares and reviews; `.polyrepo.json` beside it, in the knowledge repo, holds only what is yours:
  - its format version, where the workspace is (`"root": ".."`, the folder above), which folder is the hub and the system's name (copied from `hub/polyrepo.json` each time it is written);
  - which task is active;
  - the state of your checkouts at approval, which close compares with, and the task's own code at close, which a push compares with;
  - the branch and commit each worktree started from (the repo's recorded base, or the one you named with `task.py worktree --from`), kept until the task is merged or dropped;
  - the code as each reviewer started, and which reviewers answered (the last 200), so a verdict counts from a first run only, and what the last one's hook said, until the agent that ran it is told.

  It also marks the workspace, outside the hub folder and every service repo, so a deleted, moved or broken hub leaves the gate on; `workspace.py scaffold` creates it, and only polyrepo's scripts change it. The knowledge repo's `.gitignore` keeps it out of git: it is one checkout's state, so a teammate's clone has none until their own first `scaffold`, and one person's task never gates another's.
- **One knowledge repo, the team's to clone.** The hub, the marker and the files that load the hub live in one repo the team clones next to its repos, instead of a hub folder plus files at the workspace root that nobody versions. A clone brings everything a teammate needs ([the FAQ](faq.md), "A teammate wants the same setup"). It is named `polyrepo` unless the team names it otherwise, and can be a repo the team already has (its files stay as they are; outside `hub/` the gate leaves them alone), or the monorepo itself.
- **Three setups, one model.** A monorepo, a new system and repos side by side differ only in where the code is. In a monorepo each top folder is a **unit**, registered like a repo with a `path` inside the knowledge repo, so scope, the gate, service pages and test commands work per unit as they do per repo; the units of a task share one worktree of the knowledge repo, its task records stay in the main checkout, and the hub's commits are no change to the units' code.
- **No path is written down.** The marker names the workspace as the folder above it, never as an absolute path, so a workspace moved or renamed keeps working, and the same knowledge repo works on every machine. The cost: a copy of the knowledge repo with its marker is a workspace wherever it lands ([limits](gate.md#limits)); a clone leaves the marker out.
- **Hook time limits far above their usual time.** The plan gate and the session start usually take well under a second, so a longer limit would only keep you waiting where something hangs. Recording your approval and the reviewer's verdict runs once per task, and its work grows with the repos: you wait for it anyway, and a cut-off run would record nothing. Approval reads every checkout in parallel. The limits, and what happens past each: [gate.md › What it checks](gate.md#what-it-checks).
- **Plugin updates never overwrite the team's text.** A template file, the hub's `CLAUDE.md` and `AGENTS.md` included, is replaced only while it is still exactly as the plugin wrote it, judged by the hash the hub recorded, not by a version or by git: a version stamp falls behind when an update leaves the templates alone, and a hub needn't be in git. One the team edited gets the plugin's change merged in, from the text it was written from: the plugin ships that text, since the hub records only a hash and stays free of copies. How to update: [the FAQ](faq.md), "I updated the plugin".
- **Each team changes its own repos.** A session started in a workspace whose gate is on may read a peer team's hub and repos, but its file tools can't write into another workspace, or into a peer hub listed in `peers` and that hub's repos, whatever its task (a later `cd` doesn't change which workspace is the session's).

  A change there goes into the plan as a dependency, agreed with that team, and their own session makes it under their own approval. Shell commands and a session started outside any workspace aren't covered ([the FAQ](faq.md)).
- **Tool-agnostic knowledge, no dependencies.** Markdown with an `AGENTS.md` entry point, so other tools and new teammates get it too; the plugin runs on the Python standard library, the demo scripts on bash 3.2 (CI runs both on macOS when started by hand).

## Teams

**One team, many engineers.** The knowledge repo is a normal git repo. Tasks, plans and approvals are committed, so everyone sees what is in flight, who owns it (`owner:` in the task README) and who approved what; which task is *yours* stays on your machine ([yours apart from the team's](#design-choices)). So does the state of your checkouts at approval, which close compares with: a teammate who takes over a task approves its plan again in their checkout before it closes there, since close can't tell what changed in checkouts it never recorded. Changes to `rules.md` and `learnings.md` go through the knowledge repo's pull requests: the team's review is the approval of a lesson.

**Many teams.** Each team has its own workspace and hub for its repos. Record a contract with another team in your ecosystem map, with the owning team. To answer "who consumes this?" across teams, list the other teams' hubs in `polyrepo.json`:

```json
{ "peers": ["../../../loyalty/polyrepo/hub"] }
```

That is the [ticketing hub](../examples/ticketing/polyrepo/)'s own setting: the [loyalty](../examples/loyalty/) team consumes its `booking.created` event. Paths are relative to your hub, one per team; with both workspaces side by side, three folders up leads out of yours. `/polyrepo:ask` then searches their service pages too and prints their repos as `<team>:<repo>`, for example `loyalty:points-worker`. The team label is the `name` in the peer hub's `polyrepo.json` (both teams' knowledge repos are often named `polyrepo`); without one, the peer hub's folder name, or, when that folder is named like your own hub (`hub`), the peer's workspace folder, the one above its knowledge repo. polyrepo only reads peer hubs ([each team changes its own repos](#design-choices)). `/polyrepo:ask` reads them through `query.py`, with no prompt; when the agent opens a file in a peer hub outside your workspace folder, Claude Code asks first. To skip that, add the peer hub as a working directory: `claude --add-dir ../loyalty/polyrepo/hub`, or `permissions.additionalDirectories` in the workspace's `.claude/settings.json`.

## Configuration

`hub/polyrepo.json` (in the knowledge repo):

```json
{
  "repos": [{ "name": "booking-api", "path": "booking-api", "role": "bookings and events API", "test": "dotnet test" }],
  "gates": { "enforcePlan": true, "maxRounds": 3 },
  "peers": [],
  "extensions": { "verify-secrets": { "required": true, "command": "python3 {hub}/skills/verify-secrets/scan.py .", "scope": "repo" } }
}
```

A full one, with eight repos, a peer hub and six extensions: [`examples/ticketing/polyrepo/hub/polyrepo.json`](../examples/ticketing/polyrepo/hub/polyrepo.json).

- **`repos`:** `init` fills it (`workspace.py set-repo <repo> --role ... --test ... --base-branch ...`); `path` is the repo's folder from the workspace root, and a monorepo's unit has one inside the knowledge repo (`polyrepo/points-api`). A repo not cloned on your machine stays listed, since the file is the team's, and approval refuses a plan that scopes it until you clone it. The `test` command is what `/polyrepo:verify` runs as evidence; it is fixed at approval and shown to you there, and approval is refused for a repo without one. `baseBranch` is the branch its tasks start from ([worktrees](workflow.md#worktrees)).
- **`monorepo`:** `true` in setup 1 (`scaffold --monorepo`): `discover` registers each top folder of the knowledge repo as a unit.
- **`gates.enforcePlan`:** you (not the agent) can set it to `false` to turn the plan gate off. Edits, pushes and every other check of the gate's (scheduled prompts, approving from the shell, git in the hub, the knowledge repo) are then off, and the approval, evidence and review records, `polyrepo.json` and the marker lose their protection: close still reads them, but they could be forged, until you turn it back on (the analysts' write limit stays).
- **`gates.maxRounds`:** failures in a row allowed in one approval round (3 when it isn't set; `0`: no limit; [when it keeps failing](workflow.md#what-done-means)).
- **`peers`:** other teams' hubs, which `/polyrepo:ask` reads but never writes ([Teams](#teams)).
- **`name` and `templates`:** written by `scaffold` and `doctor`: the system's name, and a hash of each template file as the plugin wrote it, so an update knows which ones the team changed.
- **`extensions`:** the team's required checks. `workspace.py add-extension` writes them; `{hub}` and `{root}` in a command become those paths; `scope` is `repo` (each repo in scope) or `workspace` (once, in the task's view `.worktrees/<id>/`).
- **Who changes it:** not the agent directly, while the plan gate is on. `set-repo` changes only a repo's role, test command and base branch (or registers a planned repo), `add-extension` can add or require a check but never relax one, and a test command or check counts only once you approve it.

Next: [the workflow](workflow.md), stage by stage, with every command and who may run it.
