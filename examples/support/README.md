# Support demo: a new system

A third team, to show setup 2: a system that has no code yet. The support team wants one screen where an agent types a customer's email and sees their bookings (the [ticketing](../ticketing) team's) and their loyalty points (the [loyalty](../loyalty) team's). Nothing exists to analyse, so init writes an empty hub, and the first task plans the repo.

## Try it

There is nothing to copy: start in an empty folder next to the other two demos.

```bash
mkdir -p ~/polyrepo-demo/support && cd ~/polyrepo-demo/support && claude
```

```text
/polyrepo:init support
```

Choose setup 2 and keep the name `polyrepo`. Init writes the knowledge repo with an empty hub and skips the analysis. Then list the other teams' hubs as peers in `polyrepo/hub/polyrepo.json`, so the first task can read their contracts:

```json
{ "peers": ["../../../ticketing/polyrepo/hub", "../../../loyalty/polyrepo/hub"] }
```

and, in a new session, start the first task:

```text
/polyrepo:task Let support agents see a customer's bookings and loyalty points in one place
```

## The knowledge repo

[`polyrepo/`](polyrepo/) is that knowledge repo after the first task's plan, before approval (one run's output as it came: its spec names the peers' routes it reads in words, without the `query.py route` output the spec template asks for): what init wrote, the peers line, and what the task wrote. The task files are one run's output (Sonnet 5.5, 2026-12-07), unedited but for the owner line. The planned page's comment names `/polyrepo:refresh`, as the task skill then said for every system; a new system runs `/polyrepo:init` again, as below.

| File | What it is |
|---|---|
| [`hub/tasks/feature-001-…/intent.md`](polyrepo/hub/tasks/feature-001-let-support-agents-see-a-customer-s-book/intent.md) | The problem, and the peers' contracts the view needs, each cited from their hubs. The run stopped here with six questions; the operator took each recommendation, and the answers are recorded in this file |
| [`spec.md`](polyrepo/hub/tasks/feature-001-let-support-agents-see-a-customer-s-book/spec.md), [`plan.md`](polyrepo/hub/tasks/feature-001-let-support-agents-see-a-customer-s-book/plan.md) | Seven acceptance criteria and the plan for a new repo, `support-console`, with a proof line for each criterion. No change to the other teams' repos |
| [`hub/services/support-console.md`](polyrepo/hub/services/support-console.md) | The new repo's page, `status: planned`, which `/polyrepo:init` replaces after the first merge |
| [`hub/polyrepo.json`](polyrepo/hub/polyrepo.json) | `support-console` registered as `planned`, and the two peers |
| [`hub/system/`](polyrepo/hub/system/) | Still the templates: init maps the system after the first merge |

The plan registers the new repo with `workspace.py set-repo support-console --planned`. The operator ran that command: the answers came as a plain reply, and the task skill's pre-approved commands hold only in the turn it starts, so the run asked for it.

## What comes next

You type `/polyrepo:approve`; the build creates `support-console` next to `polyrepo/` and runs its tests as evidence; `/polyrepo:verify` closes the task. After the first merge, `/polyrepo:init` again maps the new repo and writes the system overview. The other teams don't list this hub: support reads theirs, and nothing of theirs changes.
