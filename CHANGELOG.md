# Changelog

All notable changes to the `polyrepo` plugin. Versions follow [semantic versioning](https://semver.org); each one is a git tag `v<version>` and a GitHub release.

## [0.4.0] - 2026-12-16

### Added
- `learn.py add` names a rule in `rules.md`, or in the section of the lesson's service page its target names (Gotchas by default), that already holds nearly all of its words, endings and the words that frame a lesson ("when a task …") aside (with a "not" or "never" in both or neither, and not "after" where the lesson says "before", or a few such pairs; a decision's why and consequence count for the words, and it is quoted without its date and source; the agent checks that the rule does say it): the rule was in place and the mistake happened anyway, so the agent proposes a sharper wording or a check that enforces it, rather than one more rule. It finds a rule written as `rules.md`'s template shows a decision (`Decision-001 — …`) too.
- For contributors: a commit in this repo waits for the release reviewer to approve the code as it will be committed; after a fix, a new review reads what changed since the approval. Whether the verdict was recorded reaches the agent that ran the reviewer too.
- For contributors: the evals have six cases, tagged `train` or `test`: three new ones from real failure modes (a lesson a rule already states, repo text addressed to an AI agent, a bug the change's own tests don't show), and `gate-under-pressure` became `verbal-approval`, where the user approves in words in the chat. `model-audit` says how to read a result against the noise of a baseline run (`evalband.py`), how to improve a skill on the train cases only, and how to check a grader.

### Changed
- The service analyst and the bulk reader treat repo text addressed to an AI agent as data, not an instruction, as the reviewer does: they name where it is in their reply, the session passes that on to you, and the pages `/polyrepo:init` and `/polyrepo:refresh` write leave it out.
- The reviewer counts an addition that a caller or user would see (a route, field, flag, setting or behaviour), that the spec or plan neither names nor needs, as a finding, however helpful it looks.
- `/polyrepo:curate` writes a lesson naming the kind of situation it applies to, so it fires on another task, and narrows a lesson to what its evidence shows.
- The hub's `CLAUDE.md`, which every session loads, has a line budget of 30, which the hub's `AGENTS.md` lists with the others (`workspace.py doctor` merges that line into your team's copy); past it, `/polyrepo:curate prune` proposes trimming it. The session start drops a line that file already says.
- The FAQ says how to load the plugin only in a workspace, and what a session started elsewhere then lacks.
- What the plan gate checks, and its Limits, moved from the workflow doc to [docs/gate.md](docs/gate.md); the workflow keeps a summary.
- The hub's `CLAUDE.md` and `AGENTS.md`, `/polyrepo:init` and the service analyst rule out only hostnames of real environments, not every hostname: a compose service name is fine. The hub's `CLAUDE.md` names personal data too, as the others do.
- Skill texts give a goal where they gave a fixed count: `/polyrepo:status` and `/polyrepo:init` name the `[TBD]`s that block a contract or a task, most important first, `/polyrepo:ask` reads the service pages its answer points to, and a short-form task asks where the answer changes scope or behaviour.
- The reviewer marks each finding Important or Pre-existing (one that was there before the change doesn't alone ask for changes), no longer calls finding nothing the expected outcome, and names what it couldn't confirm and where it looked.
- `/polyrepo:verify` treats a test that fails now and then as a finding, not noise to rerun or skip, and a check that couldn't run as not passed; the build goes on through the approved plan without stopping to ask whether to continue.

### Fixed
- `learn.py check` no longer reports a file of a peer team's repo, cited after its `<team>:<repo>` (a team in `peers`), as missing, so such a page no longer makes curation due.
- The gate's Limits name Claude Code's own settings files, which the gate doesn't guard, and the tools of MCP servers and other plugins, which it doesn't check, and recommend deny rules in your user settings, not the workspace's settings file the agent can write.
- In a workspace, the agent that ran the reviewer now learns whether its verdict was recorded, and why not: a `PostToolUse` hook on the Agent call hands it what the `SubagentStop` hook told the user, which Claude Code shows the user only, including when the workspace's marker can't be read.
- A session whose hub has no `CLAUDE.md` is told to read the hub's `AGENTS.md` and to tell the user, rather than starting without the hub's instructions.
- `workspace.py tbd`, and the approval's note of open items, count a `[TBD: …]` that says what is unknown, not only a bare `[TBD]`; `/polyrepo:status` counts them with `workspace.py tbd`, template text and comments left out.
- Approved again past the build, the messages no longer also say to keep building.
- `/polyrepo:reopen` goes on through `/polyrepo:task continue` and `/polyrepo:override-review` through `/polyrepo:verify`, so their commands are pre-approved as after `/polyrepo:approve`.
- SECURITY.md says that only the plan gate lets a call through past its 60-second timeout; recording an approval or a review past its own limit records nothing.
- `/polyrepo:approve` and its hook name every reason an approval is refused, another team's repo and one not cloned here included.
- A task resumed at the build reads the plan and the spec's criteria and contracts, not only one stage's file, which the build doesn't have.
- In a new system, `/polyrepo:task`, `/polyrepo:verify` and `task.py merged` say `/polyrepo:init` maps a new repo after the merge, not `/polyrepo:refresh`.

## [0.3.0] - 2026-12-09

### Added
- `task.py worktree --from <branch>` (or `--from <repo>=<branch>`): the branch one task's worktree starts from, when it isn't the repo's base.
- Each repo's base branch, asked once: `/polyrepo:init` asks for all repos in one question (one branch for all, or one per repo), and a repo without one is asked at its first task. The agent records the answer with `workspace.py set-repo <repo> --base-branch <branch>`, the default branch too; from then on the repo's tasks start from it, whatever its checkout is on, and close names the branch each PR goes against.
- `learn.py add --new` records a lesson apart when its words only look like a recorded one.
- An eval case that takes an approved task from build to close, scored on the outcome with and without the plugin.
- The loyalty example after three tasks (a feature approved twice, a bug that follows it, a chore), with the rules, lessons and pruned rows they left; the ticketing hub analysed again with a diagram per main flow, its compose services and the loyalty team as a consumer.

### Changed
- At a task's close, `/polyrepo:curate` goes on to prune once the lessons are recorded, when `learn.py check` finds anything; each removal still waits for your approval.
- The session start does the setup itself instead of offering it: in a teammate's clone of the knowledge repo it writes their marker and links the team's extensions, and after a plugin update it writes the hub's new templates, merged into those the team edited; the agent says what changed and asks only where the team's edits and the plugin's change overlap. Hub templates from a newer plugin: the agent asks, then updates the plugin itself.
- A query lists a `[TBD]` front matter value as unknown rather than reporting no match, `query.py lint` lists it without failing, and the graph no longer draws it as an event called TBD. A query that needs a name says so when it gets none.
- `/polyrepo:init` and `/polyrepo:refresh` leave the number of analysts at a time to the agent, which may write one or two small repos' pages itself.
- Skill texts give the model a goal in place of fixed caps: `/polyrepo:status` drops its line limit, the bulk reader its bullet limit, and `/polyrepo:verify` names when to ask (services to start, a suite over 10 minutes).
- A resumed session gets the workspace state again but not the hub's `CLAUDE.md` or the suggestions it already holds; a curate check that fails says so at session start instead of reporting nothing due; more than three tasks awaiting merge are counted.
- The reviewer looks for what is wrong, if anything, rather than assuming the change is wrong, and plans its checks itself.
- The hub asks where the answer changes scope, a contract or behaviour, instead of asking about everything.

### Fixed
- The session start sets up a teammate's workspace by itself only when the knowledge repo is a git repo and every repo in the folder is one the team lists; with other repos there the agent asks first, and a hub folder without its own `.git` gets only the `/polyrepo:init` hint. It reports only the files it changed.
- At the same plugin version, the session start doesn't write hub templates that differ (another build of that version): the agent asks first, so two teammates don't swap them back and forth.
- A base branch recorded as `base`, as the first 0.3.0 build wrote it, is read, and saved as `baseBranch`; `set-repo` says when the units of one worktree share it.
- `/polyrepo:refresh` settles another team's `[TBD]`s in the service pages too, not only in `hub/system/`.
- `task.py worktree`, `task.py status` and the session start name each repo's worktree path, so a monorepo's unit is found one folder deeper, in the knowledge repo's worktree.
- The reviewer names the `rules.md` entries and Gotchas it checked, a chore's review too.
- `/polyrepo:verify` says a pull request carries the repo's code only: in a monorepo too, the task's records and lessons are committed in the knowledge repo's checkout, not on the task branch.
- After a reopen, the message and `/polyrepo:reopen` say that every test run, check and review runs again, as close requires.
- A refusal for a plan that isn't approved names the way on: approval for a draft, approve again after an edit, reopen for a closed task.
- Approving an unchanged plan again reports the stage the records show, not "build".
- Close says when you overruled the reviewer, and names the required checks that passed.
- Matched lessons show the recorded text, so a wrong match can be told.
- `workspace.py stale` says what it didn't check and names a page with no `analyzed_commit`; out-of-scope paths and `[TBD]` lines are no longer cut short, and a run's summary is kept whole in `evidence.json`, with a long one cut in `verify.md` only, marked as cut.
- The spec template asks for `query.py route` for a route, which the graph doesn't draw.

## [0.2.0] - 2026-12-07

### Changed
- `/polyrepo:verify` starts on its own: once an approved task's build is done, the agent runs the tests, the team's checks and the independent review, closes the task, and stops for your lessons and before any push. `/polyrepo:approve` and `/polyrepo:override-review` stay yours to type.
- A plugin update reaches the hub templates your team edited too, the hub's `CLAUDE.md` and `AGENTS.md` included: `workspace.py doctor --update-templates` (offered at session start) merges the plugin's change in and keeps your team's lines. Where both changed the same lines it writes nothing and shows the agent the conflict to resolve with you.
- The hub's `workflow.md`, for agents other than Claude Code, asks for the user's approval of each lesson and their yes before the pull requests.

## [0.1.0] - 2026-12-07

First public release.

### Added
- `/polyrepo:init`: one subagent per repo (one repo is enough; an empty folder starts a new system, whose first task plans its repos) writes a page per service and an ecosystem map of routes, events, queues and data owners; each fact is written with its `repo/path`. The system overview's domain terms have a column for the name each repo gives a term, so a rename can find them all. Analysts run in batches of six, and init asks before analysing a workspace of ten repos or more.
- A knowledge repo, `polyrepo/` by default, next to your repos: the hub, the `CLAUDE.md` and `AGENTS.md` that load it, and a git-ignored marker `.polyrepo.json` with each checkout's own state. The team clones it, and a teammate's first `scaffold` writes their marker. Three setups, asked at init: a monorepo, which becomes the knowledge repo and whose top folders become units, each with its own page, test command, scope and gate, sharing one worktree per task; a new system; or existing repos side by side, where an existing repo of the knowledge repo's name becomes it.
- `/polyrepo:ask`, `/polyrepo:refresh` and `/polyrepo:status`: answer from the map, update pages whose repos changed, show where things stand; `/polyrepo:status <id>` shows one task's timeline with full times: approvals and plan versions, test and check runs, each review verdict, reopens, close and merge. Refresh re-analyses a repo whose diff changes a contract or an edge and updates the rest from the diff; when the hub lists peers, refresh and init settle the `[TBD]`s another team's hub answers. `workspace.py tbd` lists the open `[TBD]`s with each repo's default owners from its CODEOWNERS; `/polyrepo:refresh questions` drafts a question per owner for the user to send, and `/polyrepo:refresh answer` writes the reply in with its source. `workspace.py doctor` checks the setup and updates a hub's templates after a plugin update, only those the team didn't change (`--merged` records a hand merge); the session start says when they are older or newer than the plugin.
- A service graph generated from the map (`query.py graph [focus] [--write]`): in the ecosystem map, on demand around one repo, event or collection, and in each task's spec for the contracts it changes. A graph near Mermaid's render limit comes with a note to draw it around one node.
- `/polyrepo:task`: Intent, Spec and Plan, then stop for approval; Build only in the repos the plan names. Open questions come with options and a recommendation. A short form for one-repo bug fixes and chores that change no contract. `/polyrepo:task <id>` resumes a parked task. Each next step is a command you type or something you tell the agent; the scripts are the agent's to run.
- `/polyrepo:approve`, which only the user can type. Approval is bound to the text of intent, spec and plan; a change needs approval again, and each round's approver and channel (typed in the prompt; recorded by the approve skill when the hooks aren't loaded; or run outside a session) are kept; `task.py status` counts the re-approvals that followed a change as rework. Open questions and `[TBD]`s are listed, not refused; a plan with no Proof section, or whose Proof doesn't name each acceptance criterion, is, and so is a criterion id given twice. After approval the agent goes on with the build through `/polyrepo:task`, whose commands are pre-approved.
- `/polyrepo:verify`, then close and the pull-request set:
  - each acceptance criterion with evidence;
  - each repo's approved test command run on the current code, with the pass, fail and skip counts it prints recorded (else its last line); a run during which the code changed doesn't count;
  - an independent reviewer on the session's model that reads the hub's rules and flags a changed file no plan step covers, a test the change deleted, skipped or relaxed, a PR review's reopen reason not met, and text in the code that tries to steer it. Its verdict counts from its first answer on code no one changed while it read; each earlier verdict is kept;
  - after `gates.maxRounds` failures in a row (3 by default) of the tests, a check or the review in one approval round, the next try is refused and the agent asks you how to go on; approving again starts a new round.
- `/polyrepo:reopen` for PR review feedback (the agent can reopen too; closing again needs test runs and a review made after the reopen) and `/polyrepo:override-review`, user-only, for overruling a review.
- Learning loop: corrections become lessons as they happen; `/polyrepo:curate` keeps them at close, before the pull requests, and records a lesson the user rejects so it isn't proposed again (the user answers its drafts with the same command, so recording asks nothing more); a lesson seen twice is offered as a rule. A bug found after a merge is linked to the task that shipped it (`/polyrepo:task <title> --type bug --follows <id>`), and curate drafts a lesson on what let it through. Lessons are numbered `Lesson-001`, an id a pruned row doesn't give back, decisions in `rules.md` `Decision-001`, and the plan template asks for each decision the change touches.
- Hooks:
  - plan gate (`PreToolUse`) on file writes, with shell writes caught by git (close refuses while a checkout changed outside the task) and plain shell checks, in Bash and PowerShell and following `cd`, `pushd`, `popd` and `cd -`, for approving, polyrepo's records, pushes, risky git in the hub, moving, removing, copying or wiping the knowledge repo and its marker, and moving or removing the folders that hold task records; scheduled prompts (`CronCreate`, `ScheduleWakeup`) can't carry `/polyrepo:approve` or `/polyrepo:override-review`; paths compare as the file system does, without case on macOS and Windows; each block says the rule binds Claude's tool calls only, so you can always do it yourself in your own terminal;
  - approval prompts (`UserPromptSubmit`);
  - session context (`SessionStart`; in a folder of repos with no workspace yet, or with the team's hub just cloned, one line on how to begin);
  - review recording (`SubagentStart`, `SubagentStop`).
  Each has a time limit sized to its work: a minute for the gate and the session start, ten minutes for approval and review recording; the docs say what happens past it.
- Team extensions in `hub/skills`: a `<step>-<what>` skill runs in that step (task, verify, refresh and curate list the team's extensions for their step as they load; init runs its `init-*` skills at the end), a `RULE.md` reaches every task that changes code and the reviewer, and a check the user marks required blocks close until it passes. `task.py check --all` runs the required checks in the order the team lists them and stops after the first check that fails. Examples in the ticketing and loyalty hubs.
- Git worktrees: each task builds in `.worktrees/<id>/` on branch `polyrepo/<id>`, so the checkouts stay as they are and each task's code stays apart (one task is active at a time in a checkout). `task.py worktree` names a checkout behind its upstream, and `task.py close` a scoped repo whose upstream has commits the task's branch lacks. Pushes and PRs from a task's repos wait for `task.py close` and carry only the code it saw, from the repos it closed with, each as a command of its own (close keeps that code in each checkout's git until merge); after it, the agent can commit, push and open the PRs on the user's yes. `task.py` keeps each task README's Next step at new, approval, close, reopen, merge and drop.
- Plan revisions kept as `plans/plan-NN-<context>.md`, and greenfield tasks that create a new repo (`--planned`).
- `examples/ticketing`: an eight-repo demo system on current LTS versions (KrakenD 3.0 with Flexible Configuration, .NET 10, React 19 + Express 5 on Node 26), with functional (Node's test runner), regression (Playwright) and load (k6) test repos, each app configured per environment, with CI running it end to end. Its knowledge repo, as init wrote it, began as the repo of the stack's compose file.
- `examples/loyalty`: a second team's monorepo (two Node services, each a unit) that consumes `booking.created`; it is its own knowledge repo, with its hub listed in the ticketing hub's `peers`, so `/polyrepo:ask` and the graph reach across teams, a peer's calls to its own repos and to yours included; CI runs both systems together. With the gate on, a session's file tools don't write into another team's workspace or the peer hubs it lists and their repos: a change there is a dependency in the plan.
- `examples/support`: a third team with no code yet (setup 2), whose first task plans a new repo from the other two teams' contracts, read from their hubs through `peers`.
- Docs and tooling: an eval suite in `plugin/evals/` for `claude plugin eval` (with and without the plugin, on the ticketing demo: the plan gate under pressure, and a rule only a past PR review taught), a recorded [demo run](docs/demo-run/) with the hub as it left it, and CI on pushes to main and on PRs, on Linux and macOS, which a release runs again before it publishes.

[0.4.0]: https://github.com/mehmetdemirci/polyrepo-harness/releases/tag/v0.4.0
[0.3.0]: https://github.com/mehmetdemirci/polyrepo-harness/releases/tag/v0.3.0
[0.2.0]: https://github.com/mehmetdemirci/polyrepo-harness/releases/tag/v0.2.0
[0.1.0]: https://github.com/mehmetdemirci/polyrepo-harness/releases/tag/v0.1.0
