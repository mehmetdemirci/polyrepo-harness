# The knowledge repo `/polyrepo:init` writes

This is the knowledge repo of the [ticketing demo](..) (setup 3). It began as the team's repo for the stack's `docker-compose.yml`, which no service owns, next to the eight service repos. One `/polyrepo:init ticketing` kept its name, `polyrepo`, so that repo became the knowledge repo: init added the hub, and `CLAUDE.md`, `AGENTS.md` and `.gitignore` beside it, and the team's extensions came after. `make-demo.sh` makes `polyrepo/` with the compose file alone, as it was before init, so you run init on the repos yourself. The service pages and the system files are an init re-run with the loyalty hub as a peer and the team's `init-compose-services` at its end (Opus 5.5 with Sonnet 5.5 analysts, 2026-12-09, about 4 minutes by the wall clock), unedited but for the line numbers of its citations of the loyalty hub's `points-worker` page, which gained a line when that hub was refreshed; the rest was regenerated with the plugin's scripts. Two lines you write yourself in `hub/polyrepo.json`: `peers`, which lists the [loyalty team's hub](../../loyalty/) by its place in a workspace beside this one (`../../../loyalty/polyrepo/hub`), not by its place in this repo, and `gates.maxRounds`, five failed rounds in a row before the agent stops and asks. The marker, `.polyrepo.json`, is each checkout's own and stays out of git. The [evals](../../../plugin/evals/) build their workspace from the demo and this hub.

| File | What it is |
|---|---|
| [`hub/system/ecosystem.md`](hub/system/ecosystem.md) | Every route, event, queue and data owner across the repos, with a graph drawn from the service pages |
| [`hub/services/booking-api.md`](hub/services/booking-api.md) | One page per repo: role, how to build and test it, contracts, gotchas, each with its source |
| [`hub/system/overview.md`](hub/system/overview.md) | The system in a page: domain language, flows, known unknowns (`[TBD]`) |
| [`hub/AGENTS.md`](hub/AGENTS.md) | Which hub files each kind of task needs; for any AI tool |
| [`hub/CLAUDE.md`](hub/CLAUDE.md), [`CLAUDE.md`](CLAUDE.md), [`AGENTS.md`](AGENTS.md) | What every session loads: a few rules, and the pointers that load the hub (a session at the workspace root gets the hub's `CLAUDE.md` from the session start) |
| [`.gitignore`](.gitignore) | Keeps the marker, `.polyrepo.json`, out of git: each checkout's own active task and records |
| [`docker-compose.yml`](docker-compose.yml) | The whole stack, which no service repo owns: `docker compose up -d --build --wait` here. It is outside `hub/`, so the gate leaves it to the team: changing it needs no plan |
| [`hub/polyrepo.json`](hub/polyrepo.json) | The repos, their roles and test commands, the gate settings, the peer hubs, and what the templates were written from (for `workspace.py doctor`) |
| [`hub/rules.md`](hub/rules.md), [`hub/learnings.md`](hub/learnings.md) | Empty at first but for the team's rule extension; they fill with the lessons you approve |
| [`hub/skills/`](hub/skills/) | The team's extensions, below |
| [`hub/tasks/_template/`](hub/tasks/_template/) | The files a task fills in: intent, spec, plan, verify |

Each service page's front matter (`publishes`, `consumes`, `calls`, `owns_data`) is what `/polyrepo:ask` answers from, for example `who-consumes booking.created` → `notification-service  polyrepo/hub/services/notification-service.md:7`, and from the peer hub `loyalty:points-worker  ../loyalty/polyrepo/hub/services/points-worker.md:7`.

The `analyzed_commit` lines point at the commits of that run's local copies of the demo, so they won't match yours: run `/polyrepo:init` on your own copy to get your own hub.

The hub at the end of the [recorded run](../../../docs/demo-run/), on the six repos the demo had then, with its tasks, lessons and rules filled in: [docs/demo-run/hub](../../../docs/demo-run/hub/).

## The team's extensions

A team extends polyrepo-harness with its own skills and rules, kept in the hub so everyone gets them ([how they work](../../../docs/workflow.md#team-extensions)). This team has six, in [`hub/skills/`](hub/skills/):

| Extension | Kind | What it does |
|---|---|---|
| [`verify-secrets`](hub/skills/verify-secrets/) | skill + required check | Scans each changed repo for secrets with a small stdlib scanner, [`scan.py`](hub/skills/verify-secrets/scan.py) |
| [`verify-e2e`](hub/skills/verify-e2e/) | skill + required check | Runs the Playwright suites against the whole Docker Compose stack, once per task in its view of the workspace |
| [`no-magic-strings`](hub/skills/no-magic-strings/) | rule | Shared names (routes, routing keys, collections, statuses) live in named constants; it is in [`hub/rules.md`](hub/rules.md), so the reviewer checks it |
| [`task-design-system`](hub/skills/task-design-system/) | skill | Before approval, checks UI work against the team's Design System artifact in Claude and lists new tokens and components in the spec |
| [`refresh-design-sync`](hub/skills/refresh-design-sync/) | skill | After a refresh, sends the UI repo's changed tokens and components to that design system, after the user agrees |
| [`init-compose-services`](hub/skills/init-compose-services/) | skill | At the end of init, ties each service the compose file builds to its repo's page, since no analyst reads the knowledge repo's own files |

They were added from the workspace, as a team adds them (the agent runs these when you ask for them):

```bash
P=<path to polyrepo-harness>/plugin/scripts
E=<path to polyrepo-harness>/examples/ticketing/polyrepo/hub/skills   # or the folder a team keeps them in
python3 $P/workspace.py add-extension $E/verify-secrets --required --command 'python3 {hub}/skills/verify-secrets/scan.py .'
python3 $P/workspace.py add-extension $E/verify-e2e --required --scope workspace \
  --command 'TICKETING_ROOT={root} docker compose -f {hub}/../docker-compose.yml up -d --build --wait && cd e2e-tests && npm run test:api && npm run test:ui'
python3 $P/workspace.py add-extension $E/no-magic-strings
python3 $P/workspace.py add-extension $E/task-design-system
python3 $P/workspace.py add-extension $E/refresh-design-sync
python3 $P/workspace.py add-extension $E/init-compose-services
```

`{hub}` becomes the hub's path. A `repo` check runs in each repo the task changes; a `workspace` check runs once, in the task's view of the workspace (`.worktrees/<id>/`, which `{root}` points at), so it sees the task's code. The knowledge repo isn't in that view ([worktrees](../../../docs/workflow.md#worktrees)), so `verify-e2e` names its compose file as `{hub}/../docker-compose.yml`, and `TICKETING_ROOT={root}` makes the compose file build the view's repos. `polyrepo.json` › `extensions` records which are required and their commands; `rules.md` holds the rule between markers. A clone of the knowledge repo brings them along, and the first `scaffold` on a machine links the skills into the workspace's `.claude/skills/` (`workspace.py link-extensions` does it again). To try them in your own copy of the demo, run these after `/polyrepo:init`.

Adding an extension never turns a required check optional; only you relax or remove one, in `hub/polyrepo.json` ([how](../../../docs/workflow.md#team-extensions)). The extension's files in `hub/skills/` are reviewed like the rest of the hub, in the knowledge repo's PRs. The [loyalty team](../../loyalty/README.md#the-knowledge-repo) keeps its own.

### A design system in Claude

`task-design-system` and `refresh-design-sync` keep a Design System artifact in Claude in step with the code:
- **The code is the source.** A new component or token is built in the UI repo through an approved task.
- **Code → design.** After the PR merges, `/polyrepo:refresh` sends only the changed tokens and components to the design system.
- **Design → code.** A design made from the system comes back as a task: its acceptance criteria describe the design, and the plan gate applies as usual.

The design system's link lives in your hub, as the only line of `hub/design-system.md`. The first task that touches the UI asks you for it. The artifact stays private until you share it from its page, and neither skill copies its link or content into a service repo, a commit or a PR text.

**Tried on the demo** (2026-12-05, Sonnet 5.5, apart from the [demo run](../../../docs/demo-run/)): the first UI task asked for the link and, with the design system still empty, listed its new token and component in the spec; after the merge, `/polyrepo:refresh` sent the UI repo's tokens and components on `/refresh-design-sync yes`; a second UI task read the design system back and reused `StatusBadge` and its tokens, adding nothing new. The previews it writes are static renditions, not live components. To use them you need:
- a Design System artifact in Claude that you own or that is shared with you;
- Claude Code signed in to claude.ai, where the Artifact tool is available (not with an API key);
- its link as the only line of `hub/design-system.md`;
- a UI repo with a token file and one folder per component (the demo's `web`: `src/styles/_tokens.scss`, `src/components/`).


