# Loyalty demo: a second team

A second team next to the [ticketing demo](../ticketing), to show how hubs work across teams and how a monorepo works. The loyalty team gives customers points for their bookings: it consumes the ticketing team's `booking.created` event, but its code lives in its own workspace with its own hub. Its code is one repo, a monorepo: setup 1, where that repo becomes the knowledge repo and each service folder a unit, with its own page, test command and scope.

| Unit | Stack | Role |
|---|---|---|
| [`points-worker/`](polyrepo/points-worker) | Node 26, RabbitMQ, MongoDB | Consumes `booking.created` from the ticketing exchange and awards 10 points per seat, once per booking |
| [`points-api/`](polyrepo/points-api) | Node 26, MongoDB | `GET /points/{email}`: a customer's balance, and `GET /points/{email}/history`: one line per booking, both read from the worker's collection |

## Two workspaces, side by side

```bash
examples/ticketing/make-demo.sh    # → ~/polyrepo-demo/ticketing: eight repos side by side
examples/loyalty/make-demo.sh      # → ~/polyrepo-demo/loyalty/polyrepo: one repo with both services
```

Run `/polyrepo:init` in each workspace folder. In loyalty, choose setup 1 and keep the name `polyrepo`: the repo `make-demo.sh` made becomes the knowledge repo, and the hub goes into it, next to the code:

```
~/polyrepo-demo/loyalty/
└── polyrepo/          the monorepo, now the knowledge repo, with CLAUDE.md, AGENTS.md, .gitignore and your marker .polyrepo.json
    ├── hub/           what init writes
    ├── points-api/  points-worker/      the units
    └── docker-compose.yml  smoke.sh
```

[`polyrepo/`](polyrepo/) here is that knowledge repo as it ends up, without the marker: the code, and what init and the team added. `make-demo.sh` copies only the code, the compose file and `smoke.sh`, so you run init on clean code yourself. Then list each other's hub as a peer in the hub's `polyrepo.json` (paths are relative to the hub). In ticketing:

```json
{ "peers": ["../../../loyalty/polyrepo/hub"] }
```

and `../../../ticketing/polyrepo/hub` in loyalty.

## The knowledge repo

| File | What it is |
|---|---|
| [`hub/services/points-api.md`](polyrepo/hub/services/points-api.md), [`points-worker.md`](polyrepo/hub/services/points-worker.md) | One page per unit; [`hub/polyrepo.json`](polyrepo/hub/polyrepo.json) registers each with its `path` inside the knowledge repo (`polyrepo/points-api`), its test command, and `"monorepo": true` |
| [`hub/system/`](polyrepo/hub/system/) | The overview and the ecosystem map of the two units |
| [`CLAUDE.md`](polyrepo/CLAUDE.md), [`AGENTS.md`](polyrepo/AGENTS.md), [`hub/CLAUDE.md`](polyrepo/hub/CLAUDE.md), [`hub/AGENTS.md`](polyrepo/hub/AGENTS.md) | What every session loads, and the routing table |
| [`.gitignore`](polyrepo/.gitignore) | Keeps the marker, `.polyrepo.json`, each checkout's own, out of git |
| [`hub/skills/`](polyrepo/hub/skills/) | The team's extensions, below |

The service pages and the system files are one init's analysis of the two services (Sonnet 5.5, 2026-12-05, 1.1 minutes by the wall clock), then `/polyrepo:refresh` with the ticketing hub as a peer (Opus 5.5 with Sonnet 5.5 analysts, 2026-12-09), which settled who publishes `booking.created`, and again around [the tasks](#three-tasks-on-it) (Sonnet 5.5); unedited but for one line number in a citation of the ticketing hub, which moved when that hub was analysed again; the rest was regenerated with the plugin's scripts. One line is written by hand, `peers`, as the [ticketing knowledge repo](../ticketing/polyrepo/) does in return.

**The team's extensions,** added with `workspace.py add-extension` from the workspace:
- [`verify-secrets`](polyrepo/hub/skills/verify-secrets/), required: the same small secret scan as ticketing's, run in each unit the task changes (`--required --command 'python3 {hub}/skills/verify-secrets/scan.py .'`). Each team keeps its own copy in its hub.
- [`once-per-booking`](polyrepo/hub/skills/once-per-booking/RULE.md), a rule this monorepo's code depends on: a redelivered `booking.created` never awards points twice. `add-extension` put it in [`hub/rules.md`](polyrepo/hub/rules.md), where every task that changes code and the reviewer read it.
- [`curate-regression-test`](polyrepo/hub/skills/curate-regression-test/), a step of `/polyrepo:curate`: for each lesson from a bug or a review finding, it names the test in the unit that would have caught it and offers it as a task.

With the two workspaces side by side (`~/polyrepo-demo/ticketing` and `~/polyrepo-demo/loyalty`), the loyalty hub answers a question its own code can't: who publishes the event its worker consumes. Asked with `/polyrepo:ask`, the agent runs `query.py who-publishes booking.created`:

```text
ticketing:booking-api        publishes: booking.created                  ../ticketing/polyrepo/hub/services/booking-api.md:6
ticketing:event-publisher    publishes: booking.created                  ../ticketing/polyrepo/hub/services/event-publisher.md:6
```

`query.py graph booking.created` draws the ticketing team's repos in their own box:

```mermaid
flowchart LR
  d_points[("points")]
  r_points_worker["points-worker"]
  e_booking_created{{"booking.created"}}
  d_events[("events")]
  d_bookings[("bookings")]
  d_outbox[("outbox")]
  d_notifications[("notifications")]
  subgraph ticketing["ticketing"]
    r_ticketing_api_gateway["api-gateway"]
    r_ticketing_booking_api["booking-api"]
    r_ticketing_event_publisher["event-publisher"]
    r_ticketing_notification_service["notification-service"]
  end
  e_booking_created -->|consumes| r_points_worker
  r_points_worker ---|owns| d_points
  r_ticketing_api_gateway --> r_ticketing_booking_api
  r_ticketing_api_gateway --> r_ticketing_notification_service
  r_ticketing_booking_api -->|publishes| e_booking_created
  r_ticketing_booking_api ---|owns| d_events
  r_ticketing_booking_api ---|owns| d_bookings
  r_ticketing_booking_api ---|owns| d_outbox
  r_ticketing_event_publisher -->|publishes| e_booking_created
  d_outbox -.->|reads| r_ticketing_event_publisher
  e_booking_created -->|consumes| r_ticketing_notification_service
  r_ticketing_notification_service ---|owns| d_notifications
```

The loyalty team only reads the ticketing hub: a change on that side goes into the loyalty plan as a dependency on the ticketing team, not an edit by the loyalty agent.

## Three tasks on it

After init and one refresh, the team ran three tasks on the monorepo, each scoped to units rather than to the whole repo, and refreshed the pages after the first and the last, so they describe the code beside them. They show what a hub holds once work has gone through it:

| Task | What it shows |
|---|---|
| [`feature-001-member-points-history`](polyrepo/hub/tasks/feature-001-member-points-history/) | A task scoped to one unit, `points-api`, built in a worktree of the knowledge repo. The build departed from the plan, so the plan was updated under Deviations and approved again: [`plans/`](polyrepo/hub/tasks/feature-001-member-points-history/plans/) keeps both approved versions, and `approval.json` both rounds. The user asked for a team rule along the way; at close it went into [`rules.md`](polyrepo/hub/rules.md), and a review lesson into the page's Gotchas |
| [`bug-001-points-history-empty-limit-returns-400`](polyrepo/hub/tasks/bug-001-points-history-empty-limit-returns-400/) | A bug, with `follows:` naming the feature it came from; its plan names the rule it touches, and the rule's text changed with it. At its close, curate went on to prune the row of a lesson the first task had promoted, and a lesson the user turned down stays as `rejected` |
| [`chore-001-add-nvmrc-pinning-node-26-to-points-api-`](polyrepo/hub/tasks/chore-001-add-nvmrc-pinning-node-26-to-points-api-/) | A chore across both units. A lesson seen in the first task came back, so it was promoted to the [`points-api` page](polyrepo/hub/services/points-api.md)'s Gotchas, and a later `/polyrepo:curate prune` removed its row: [`learnings.md`](polyrepo/hub/learnings.md) keeps the open and rejected rows |

None of the three reviews names the rules and Gotchas it checked: these runs came before the reviewer was asked to. Likewise, the init's [overview](polyrepo/hub/system/overview.md) draws both services' flows in one diagram, not one per flow as `/polyrepo:init` asks; bug-001's spec names the route's only producer in words, not with the `query.py route` output the spec template now asks for, and the records predate the 0.4.0 features (a lesson a rule already states, repo text aimed at an AI agent, an addition the plan doesn't call for), which the [demo run's table](../../docs/demo-run/README.md#every-promise-and-where-it-was-tried) maps to their tests.

They ran on 2026-12-09 in headless Claude Code sessions (Sonnet 5.5) with the plugin, in a copy made by `make-demo.sh`. The maintainer approved each plan from their own terminal (`task.py approve --by terminal`, so `approval.json` says `via: terminal`); the other answers in the conversation (the questions, which lessons to keep, the merges) were given by an agent on the maintainer's instruction. The demo has no remote, so each branch was merged into `main` with git; only the first task's README has pull request texts, as the operator skipped them for the other two. The records are unedited but for `owner` and `by`, which name the demo user instead of the machine's login.

## Run it with the ticketing stack

The worker joins the ticketing stack's network to reach its RabbitMQ, so start ticketing first:

```bash
cd ~/polyrepo-demo/ticketing/polyrepo && docker compose up -d --build --wait
cd ~/polyrepo-demo/loyalty/polyrepo && docker compose up -d --build --wait
sh smoke.sh   # books 2 seats through the gateway, then waits for 20 points
```

CI runs it after the ticketing end-to-end tests. If the ticketing stack runs under another compose project name, set `TICKETING_NETWORK=<project>_default`.
