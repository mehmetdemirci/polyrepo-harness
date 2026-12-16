# Examples

Three teams, one for each setup `init` offers ([the setups](../docs/concepts.md#the-workspace)). Each folder is a workspace as it would be on your machine, with its knowledge repo in `polyrepo/`, as `/polyrepo:init` wrote it, plus the team's extensions. The ticketing hub is shown as init left it, before any task: `learnings.md` is empty, and `rules.md` holds only the extensions' rules. The loyalty hub is shown after [three tasks](loyalty/README.md#three-tasks-on-it): a feature approved twice, a bug that follows it and a chore, with the rules and lessons they left. Support has no code yet, so its hub holds its first task's plan. What a hub holds after real work is in the [recorded demo run](../docs/demo-run/), which started from this ticketing code when it had six repos.

| Folder | Setup | What it shows |
|---|---|---|
| [`ticketing/`](ticketing/) | 3, repos side by side | Eight repos (KrakenD, .NET, React + Express, and functional, regression and load tests) to run polyrepo-harness on; `make-demo.sh` turns them into separate git repos |
| [`ticketing/polyrepo/`](ticketing/polyrepo/) | | The knowledge repo next to them, which began as the repo of the stack's compose file: a page per repo, the ecosystem map, the overview, the routing table, and [the team's extensions](ticketing/polyrepo/README.md#the-teams-extensions) |
| [`loyalty/`](loyalty/) | 1, a monorepo | A second team that consumes ticketing's `booking.created`: its code is one repo, [`loyalty/polyrepo/`](loyalty/polyrepo/), which is its knowledge repo, with a unit per service and [its own extensions](loyalty/README.md#the-knowledge-repo) |
| [`support/`](support/) | 2, a new system | A third team with no code yet: [`support/polyrepo/`](support/polyrepo/) holds its first task, which plans a new repo from the other two teams' contracts, read from their hubs |

The ticketing and loyalty hubs list each other in `peers`, and support lists both, so each answers questions about the other teams' side. `make-demo.sh` copies only the code and the compose files, not what init wrote: run `/polyrepo:init` on it yourself, and compare.

## After a run

The same ticketing hub after two features, a bug fix and a dropped task, in [`docs/demo-run/hub/`](../docs/demo-run/hub/):

| Promise | Where to see it |
|---|---|
| Intent, spec and plan, approved by the user, bound to the text | [a feature's task folder](../docs/demo-run/hub/tasks/feature-001-let-customers-cancel-a-booking-and-relea/): `spec.md`, `plan.md`, `approval.json` |
| Each approved plan version kept | [`plans/`](../docs/demo-run/hub/tasks/feature-001-let-customers-cancel-a-booking-and-relea/plans/) |
| Evidence per criterion, tests run on the code as it is, an independent review | `verify.md`, `evidence.json`, `review.json` in the same folder |
| The short form for a bug fix (its UI test later added a second repo) | [bug-001](../docs/demo-run/hub/tasks/bug-001-the-book-page-says-1-seats-left-when-one/) |
| A new repo built by a task, and a reviewer that asked for changes twice | [feature-002](../docs/demo-run/hub/tasks/feature-002-add-admin-cli-support-cli-listing-a-cust/) and its page, [`services/admin-cli.md`](../docs/demo-run/hub/services/admin-cli.md) |
| A dropped task, kept as a record | [feature-003](../docs/demo-run/hub/tasks/feature-003-send-sms-as-well-as-email-on-booking-cre/) |
| Lessons approved and rejected; rejected rows keep their reason | [`learnings.md`](../docs/demo-run/hub/learnings.md) |
| A lesson becomes a rule you approve, then is pruned from the lessons | [`rules.md`](../docs/demo-run/hub/rules.md) › Conventions, the rule naming L-006 (the run's short id for Lesson-006) |
| A team rule and required checks | the `no-magic-strings` block in `rules.md`; `extensions` in [`polyrepo.json`](../docs/demo-run/hub/polyrepo.json) |
| The map refreshed after a merge | [`hub-refresh.diff`](../docs/demo-run/hub-refresh.diff), [`hub-part2.diff`](../docs/demo-run/hub-part2.diff): what each part of the run changed, starting from the hub init wrote |

Every promise, with the turn where the run tried it and the test that keeps it true: [the promise table](../docs/demo-run/README.md#every-promise-and-where-it-was-tried). A few have no example yet, only their test: default owners from CODEOWNERS in `workspace.py tbd`, a `[TBD]` settled by an owner's reply, a `Decision-NNN` rule and a lesson that names it as already in place, an `/polyrepo:override-review` record, a review history with an earlier verdict, and a team-edited hub file that `workspace.py doctor` merges.
