# init reference

The setups (step 1), then extracting the ecosystem (step 4).

## Setups
The workspace is the folder init runs in. The knowledge repo (`polyrepo/` unless the user names it) holds `hub/`, the marker `.polyrepo.json` (git-ignored), and `CLAUDE.md`/`AGENTS.md` that load the hub; the team clones it and each machine's first `scaffold . --repo <name>` writes its own marker.

| Setup | What is here | scaffold | What changes |
|---|---|---|---|
| 1, monorepo | the system's code inside the knowledge repo (an existing monorepo becomes it) | `--repo <it> --monorepo` | each top folder of the knowledge repo, but `hub/` and dot folders, is a unit: its own page, test command, scope and gate. A task's units share one worktree of the knowledge repo, `.worktrees/<id>/<name>/`. No repo pointers: the knowledge repo's CLAUDE.md loads the hub. |
| 2, greenfield | nothing, or a few new repos | `--repo <name>` | the first `/polyrepo:task` plans the repos; init runs again after the first merge to map them. |
| 3, brownfield | existing repos side by side | `--repo <name>` | the knowledge repo goes next to them; each repo may carry a pointer CLAUDE.md (`repo-pointer`). |

A large workspace: analysts run in batches of 6, and the estimate asks the user from 10 repos on. A monorepo's loose files at the knowledge repo's top (a compose file) go with the task's units: in scope when one of them is.

## Extracting the ecosystem
Use this during step 4 of `/polyrepo:init`.

### Where edges hide
| Edge | Look for |
|---|---|
| HTTP calls | base-URL settings (`*_URL`, `BaseAddress`, `baseURL`), typed HTTP clients, gateway/BFF route configs (e.g. `krakend.json` endpoints, or KrakenD Flexible Configuration settings and templates → backends), reverse-proxy tables |
| Published events | publish/send calls, outbox writers, exchange/topic names, routing keys, message type names |
| Consumed events | queue declarations and bindings, consumer/handler classes, subscription configs |
| Data ownership | collections/tables written (insert/update) vs only read; migrations; indexes created at startup |
| Contracts | DTOs/records with the same name or same fields in several repos; OpenAPI files; shared packages |
| Ordering/partitioning | partition keys, hash functions, replica index settings, prefetch, single-active-consumer |

### Rules for the map
- One row per edge, with the file that proves it on each side (`repo/path`).
- A producer without a consumer (or the reverse) is a finding: list it under "Impact" or `[TBD]`.
- Each fact lives in one file: the ecosystem map holds edges and contracts, the overview links to it rather than repeating it.
- A `[TBD]` names a decision a person can make ("Should a cancelled booking notify the customer?"), not a reminder to look again.
- Same contract declared in more than one repo → "Duplicated contracts", with every location. These are the first place cross-repo bugs come from.
- Prefer a table to prose. Keep `ecosystem.md` short; split by flow if it grows.
- Don't draw the service graph by hand: `query.py graph --write` generates it from the service pages, so it can't drift from them. The overview's diagrams are for the main request flows, which front matter can't show: one per flow, under ~15 nodes, so each stays readable.

### Impact table
For each contract, one line: "If you change X, also check A, B, C (and their tests)". This is what `/polyrepo:task` reads when it scopes a plan.
