# polyrepo-harness

[![ci](https://github.com/mehmetdemirci/polyrepo-harness/actions/workflows/ci.yml/badge.svg)](https://github.com/mehmetdemirci/polyrepo-harness/actions/workflows/ci.yml)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Many repos. One context for Claude.**

A Claude Code plugin for systems built from many repositories (microservices, a polyrepo), existing (brownfield) or new (greenfield). It gives the agent one map of the whole system, takes every change through a gated workflow where only you approve the plan, and keeps the lessons you teach it. No server and no code moved: plain Markdown, the **hub**, in one more repo, the knowledge repo, and Claude Code hooks.

**You stay the decision maker.** Claude reads, plans, builds and checks; you answer its questions, approve the plan and correct it. Those decisions are kept in the hub instead of being lost with the chat, so each task starts better informed than the last.

## The problem

Open a coding agent in one service and it sees one repo. It can't tell that the event it is about to change is re-declared in another repo and consumed by a third. Every session rediscovers the same facts, and "done" means "it compiled here".

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/banner-dark.png" />
    <img src="docs/assets/banner-light.png" alt="Many repos, one context: eight repos join one hub; the plan gate holds the change until you type /polyrepo:approve, then build, verify and review; the lessons become rules in the hub" width="900" />
  </picture>
</p>

## Install

```bash
claude plugin marketplace add mehmetdemirci/polyrepo-harness
claude plugin install polyrepo@polyrepo-harness
```

Requires Claude Code (its hooks do the gating), `git` and Python 3.8+ (standard library only); tested on macOS and Linux. The demo scripts also need `bash`. The plugin is named `polyrepo` (its commands are `/polyrepo:*`); the repo and its marketplace are `polyrepo-harness`. To update, run `claude plugin marketplace update polyrepo-harness` and `claude plugin update polyrepo@polyrepo-harness` (or use the plugin's Update button in the desktop app), then start a new session; the [FAQ](docs/faq.md) says what your hub needs then. It loads in every session; to load it only in your workspace, see the [FAQ](docs/faq.md), "Does the plugin load in my other projects?". New here? [Try it on the demo](#try-it-on-the-demo).

## Three ideas

**1. One map of the whole system.** `/polyrepo:init` writes a hub into a knowledge repo, `polyrepo/`, next to your repos (or into your monorepo, if your system is one; it asks which first): a short page per service and an ecosystem map of the routes, events, queues and data owners it finds, each fact with its source and each gap marked `[TBD]`. `/polyrepo:ask who-consumes booking.created` answers from it in one call; `/polyrepo:ask graph booking.created` draws what is within two hops of it.

**2. No code without your approval, no "done" without the goal met.** `/polyrepo:task` writes the intent, a spec with acceptance criteria and every affected contract, and a plan naming every repo it will touch, then stops (a one-repo bug fix or chore that changes no contract gets a short form of the same three). Hooks block edits until **you** type `/polyrepo:approve`, and only in the repos the plan names, in git worktrees so your checkouts stay as they are. The task closes only when each criterion has evidence, each repo's tests pass and an independent reviewer approves, on the code as it is.

**3. It keeps what you teach it.** When the agent gets something wrong, the fix goes into the harness (a rule, a hub fact, a check), not into a better prompt next time. When you correct it, it proposes the lesson; at close, before the pull requests (PRs), `/polyrepo:curate` keeps the lessons you accept. A lesson that comes back in a second task is offered as a rule that every task, and the reviewer, reads. A bug found after the merge is linked to the task that shipped it, and curate asks what let it through. `/polyrepo:curate prune` removes what the code or the model has outgrown.

```
Intent → Spec → Plan → you approve → Build → Verify → Review → Learn → Release
```

[The workflow](docs/workflow.md) is modelled on Anthropic's [AI-native SDLC playbook](https://claude.com/resources/articles/the-ai-native-sdlc-playbook), with one plan across many repos.

## Try it on the demo

`examples/ticketing` is a small system in eight repos on current LTS versions: a React app with an Express backend-for-frontend, a KrakenD gateway, three .NET 10 services sharing an outbox and a RabbitMQ event, and three test repos: functional (Node's test runner), regression (Playwright) and load (k6). The repos don't document each other; finding the connections is the plugin's job.

```mermaid
flowchart LR
  web["web · React + Express"] -- "/api/*" --> gw["api-gateway · KrakenD"]
  gw -- "/api/events, /api/bookings" --> api["booking-api · .NET"]
  gw -- "/api/notifications" --> ns
  api -- "outbox collection" --> pub["event-publisher · .NET"]
  pub -- "booking.created" --> mq[("RabbitMQ")]
  mq --> ns["notification-service · .NET"]
  e2e["e2e-tests · Playwright"] -.-> web
  e2e -.-> gw
  ft["functional-tests · node:test"] -.-> gw
  lt["load-tests · k6"] -.-> gw
```

Mapping it needs only the plugin. The task runs each repo's tests, so it needs what they need: .NET 10, Node 26 and Docker (the gateway's check runs in a container).

```bash
git clone https://github.com/mehmetdemirci/polyrepo-harness
./polyrepo-harness/examples/ticketing/make-demo.sh   # eight git repos, and polyrepo/ with the compose file, in ~/polyrepo-demo/ticketing
cd ~/polyrepo-demo/ticketing && claude
```

```text
/polyrepo:init ticketing
```

It asks first ([what, and why](examples/ticketing/README.md#try-polyrepo-harness-on-it)): setup 3 (repos side by side), the knowledge repo's name (keep `polyrepo`, the compose file's repo, which becomes it), whether to write a root `AGENTS.md`, and the branch each repo's tasks start from. Then commit that repo and, in a new session (the hub carries the context), start a task:

```text
/polyrepo:task Let customers cancel a booking and release the seats
```

The demo repos have no remote: to try the push and PR steps, add your own (`git remote add origin <url>` in each repo). To run the system itself: `docker compose up -d --build` in `~/polyrepo-demo/ticketing/polyrepo`.

- **[The knowledge repo it writes](examples/ticketing/polyrepo/)** for those eight repos: the ecosystem map with its graph, a page per service, the rules every session loads.
- **[A real run](docs/demo-run/)** of that task, on an earlier six-repo version of the demo, from request to merge: every prompt typed, the gate blocking an early edit, the evidence and review, the lessons kept, the PR texts and a PR review that reopens the task.
- Its second part tries the rest (team checks and rules, questions across two teams, a new repo, a dropped task, a lesson turned into a rule) and maps every promise to its turn and its test.

## Commands

| Command | What it does | Who starts it |
|---|---|---|
| `/polyrepo:init [name]` | Build the hub, in a knowledge repo, from your repos or monorepo, or an empty one for a new system | you, once per workspace (a teammate's clone of it needs none) |
| `/polyrepo:ask <question>` | Who publishes, consumes, calls or owns something; the service graph | you or the agent |
| `/polyrepo:task <title> [--type feature\|bug\|chore] [--follows <id>]` | Intent, spec and plan, stop for approval, then build; with a task's id instead, resume it | you or the agent |
| `/polyrepo:approve` | Approve intent, spec and plan | **only you** |
| `/polyrepo:verify` | Evidence per criterion and repo, independent review, close, lessons, PR texts | the agent, when the build is done (or you) |
| `/polyrepo:reopen <id> <reason>` | Back to Build when a PR review asks for changes | you; when you give the agent the review's comments, it runs `task.py reopen` |
| `/polyrepo:curate [<task id>]`, `/polyrepo:curate prune` | Keep a task's lessons, or prune stale ones | you or the agent |

Also `refresh`, `status` and `override-review`: [how the commands connect](docs/workflow.md#how-the-commands-connect).

**Make it yours.** Add your team's own steps and rules to the hub: a skill named `verify-secrets` runs in every `/polyrepo:verify`, a `RULE.md` reaches every task that changes code and the reviewer, and a check you mark required blocks close until it passes. [Team extensions](docs/workflow.md#team-extensions), with examples in the [ticketing](examples/ticketing/polyrepo/README.md#the-teams-extensions) and [loyalty](examples/loyalty/README.md#the-knowledge-repo) hubs. A task can also create a new repo: [greenfield](docs/workflow.md#new-repos-greenfield).

## What the hooks enforce

Each rule is a hook or script with a test in [`tests/`](tests/test_scripts.py); a second workflow runs both demo systems' containers end to end whenever the demo code changes.

| Rule | Enforced by |
|---|---|
| No edits in a service repo without an approved plan, and only in the repos it names | `PreToolUse` hook on file writes (the plan gate); git, at approval and close, for what shell commands changed |
| Only you approve or overrule the reviewer; a changed intent, spec or plan needs approval again | `UserPromptSubmit` hook, approval bound to their text; the plan gate keeps the agent from scheduling a prompt that carries your commands |
| No "done" until every criterion has evidence, each repo's approved tests and the team's required checks pass and a reviewer approves, on the current code; after repeated failures the agent stops and asks you | `task.py run`, `task.py check`, `SubagentStart` and `SubagentStop` hooks (and `PostToolUse` on the Agent call, which tells the agent whether the verdict was recorded), `task.py close` |
| Approvals, test evidence and review verdicts are written by polyrepo's scripts and hooks; the agent's file tools can't write them, nor can a plain shell write that names one or removes the folder holding them | `PreToolUse` hook |
| Pushes and pull requests come after close, and the task's branch carries only the code close saw (in the checkout that closed it) | `PreToolUse` hook on `git push` and `gh pr` |

The hooks check Claude's tool calls only: they never block your own terminal, and each block says so ([why](docs/concepts.md#design-choices)). It is a guardrail, not a sandbox: [what it doesn't catch](docs/gate.md#limits).

**Control, not speed.** The plugin isn't there to make answers better or faster: what it adds is the gate, the evidence, the review and the lessons. Mapping the system is a one-off step: `/polyrepo:init` took a few minutes for the demo's eight repos ([measured](examples/ticketing/polyrepo/)).

More: [how it works](docs/concepts.md) · [the workflow](docs/workflow.md) · [FAQ](docs/faq.md) · [examples](examples/) and [the knowledge repo it writes](examples/ticketing/polyrepo/) · [a real run](docs/demo-run/) · [changelog](CHANGELOG.md)

## Contributing

Issues welcome: what breaks on *your* repos is exactly what I want to hear. Before a PR, read [AGENTS.md](AGENTS.md) for the checks to run. Report a way past the gate privately, as [SECURITY.md](SECURITY.md) says.

Built from my experience with multi-repo teams. An independent project, not affiliated with Anthropic. [MIT](LICENSE).
