# Loyalty demo: a second team

A second team next to the [ticketing demo](../ticketing), to show how hubs work across teams and how a monorepo works. The loyalty team gives customers points for their bookings: it consumes the ticketing team's `booking.created` event, but its code lives in its own workspace with its own hub. Its code is one repo, a monorepo: setup 1, where that repo becomes the knowledge repo and each service folder a unit, with its own page, test command and scope.

| Unit | Stack | Role |
|---|---|---|
| [`points-worker/`](polyrepo/points-worker) | Node 26, RabbitMQ, MongoDB | Consumes `booking.created` from the ticketing exchange and awards 10 points per seat, once per booking |
| [`points-api/`](polyrepo/points-api) | Node 26, MongoDB | `GET /points/{email}`: a customer's balance, read from the worker's collection |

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

The service pages and the system files are one init's analysis of the two services (Sonnet 5.5, 2026-12-05, 1.1 minutes by the wall clock), unedited; the rest was regenerated with the plugin's scripts. One line is written by hand, `peers`, as the [ticketing knowledge repo](../ticketing/polyrepo/) does in return.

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
    r_ticketing_booking_api["booking-api"]
    r_ticketing_event_publisher["event-publisher"]
    r_ticketing_notification_service["notification-service"]
  end
  e_booking_created -->|consumes| r_points_worker
  r_points_worker ---|owns| d_points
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

## Run it with the ticketing stack

The worker joins the ticketing stack's network to reach its RabbitMQ, so start ticketing first:

```bash
cd ~/polyrepo-demo/ticketing/polyrepo && docker compose up -d --build --wait
cd ~/polyrepo-demo/loyalty/polyrepo && docker compose up -d --build --wait
sh smoke.sh   # books 2 seats through the gateway, then waits for 20 points
```

CI runs it after the ticketing end-to-end tests. If the ticketing stack runs under another compose project name, set `TICKETING_NETWORK=<project>_default`.
