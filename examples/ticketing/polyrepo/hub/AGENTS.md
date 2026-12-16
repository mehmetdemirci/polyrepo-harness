# ticketing — AI working agreement

This hub is the shared map for every repository in the ticketing workspace. The service repos sit next to the knowledge repo that holds it, one folder each (in a monorepo, they are its folders). Any AI agent (Claude Code, Codex, others) follows the same rules.

## Read only what the task needs
| Task | Read | Then |
|---|---|---|
| Who uses / what breaks if… | `/polyrepo:ask` (answers from service metadata) | `system/ecosystem.md` only if needed |
| Understand the system | `system/overview.md` | the `services/<repo>.md` it points to |
| Change inside one service | `services/<repo>.md`, `rules.md` | code in that repo |
| Change a contract (API, event, queue, collection) | `system/ecosystem.md`, `system/overview.md` › Domain language, `services/<each producer and consumer>.md`, `rules.md` | plan every repo in one task |
| Investigate a bug | `services/<repo>.md`, `rules.md`; search `learnings.md`, don't read it all | reproduce before fixing |
| Start or continue a task | `active` in `../.polyrepo.json` → `tasks/<id>/README.md` (other agents: `workflow.md`) | `/polyrepo:task` |
| Verify, review or release a change | `tasks/<id>/spec.md`, `plan.md`, `rules.md` | `/polyrepo:verify` |
| Add or rename a repo | `polyrepo.json` | `/polyrepo:refresh`; a task that creates one plans it (`set-repo --planned`) |
| Add a team step or rule | `skills/<name>/` (`SKILL.md` named `<step>-<what>`, or `RULE.md`) | `workspace.py add-extension` |

Never read the whole hub or scan every repo "just in case".

## Non-negotiables
- **No code without an approved plan.** Work follows `workflow.md`: Intent → Spec → Plan → the user approves → Build → Verify → Review → Learn → Release.
- **Build in the task's worktrees.** `task.py worktree` makes `.worktrees/<id>/<repo>` on branch `polyrepo/<id>` (a monorepo's unit: its folder in `.worktrees/<id>/<knowledge repo>/`); edit there, not in the checkouts.
- **No guessing.** A question whose answer changes scope, a contract or behaviour is asked, not assumed. Unknowns are written as `[TBD]`.
- **Plan and code change together.** If the implementation departs from `plan.md`, update the plan in the same change and get it re-approved.
- **Done means the goal is met.** Each acceptance criterion with evidence, each repo's approved tests and the team's required checks passing, recorded by `task.py run` and `task.py check`, an independent review; `task.py close` checks them all.
- **Every fact has a source.** Hub notes cite `repo/path:line` (a service page cites paths inside its repo). Never write secrets, hostnames of real environments (a compose service name is fine), tokens or personal data.
- **Contracts are cross-repo.** Before changing an HTTP route, event schema, queue or shared collection, check `system/ecosystem.md` for every producer and consumer.

## Budget
This file at most 60 lines, `CLAUDE.md` at most 30, `rules.md` at most 100, each service page at most 120. When a file outgrows its budget, `/polyrepo:curate prune` trims it; git keeps the history.
