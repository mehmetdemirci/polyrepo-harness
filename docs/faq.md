# FAQ

**Do I have to change my service repos?**
No. Everything lives in the knowledge repo, one more repo in the same folder (`polyrepo/`, or the name you give it); the only optional change inside a repo is a pointer `CLAUDE.md`, and `init` asks first. See [the workspace](concepts.md#the-workspace).

**One of my repos is already named `polyrepo` (or `hub`).**
`init` asks what to name the knowledge repo before it writes anything. An existing git repo of that name becomes the knowledge repo if you say yes, its files kept (in a monorepo that is the point: setup 1); otherwise give another name. A repo named `hub` is a repo like the others: the hub is `polyrepo/hub/`.

**We have a monorepo.**
That is setup 1: the monorepo becomes the knowledge repo, the hub goes inside it, and each of its top folders is a unit with its own service page, test command and scope. A task's units share one worktree of it. See [three setups](concepts.md#the-workspace).

**A teammate wants the same setup.**
They clone the knowledge repo next to their clones of the repos and start Claude in that folder: the session start sets it up itself (`workspace.py scaffold . --repo polyrepo`): their own marker, git-ignored, and links to the team's extensions, whose skills load from the next session. No new analysis. It does so when the knowledge repo is a git repo and every repo in the folder is one the team lists; with other repos there the agent asks first, since setting up would register them and put them under the plan gate. With two knowledge repos in the folder, the agent asks which one; a hub folder without its own `.git` (an unzipped copy) gets only the `/polyrepo:init` hint. Clone, don't copy ([why](gate.md#limits)).

**Where do I start Claude?**
In the folder that holds all the repos (and only there, if you turned the plugin on for that folder alone, as "Does the plugin load in my other projects?" below says). If you prefer to start inside one repo, with the plugin on for your user (the default), add the knowledge repo and the folder where tasks build (`.worktrees`) as extra directories, and let Claude load the hub's instructions:

```bash
CLAUDE_CODE_ADDITIONAL_DIRECTORIES_CLAUDE_MD=1 claude --add-dir ../polyrepo --add-dir ../.worktrees
```

**Does the plugin load in my other projects?**
Installed for your user, the default, yes: in every session its skills' and subagents' descriptions take about a thousand tokens, and its hooks run; outside a workspace the session start at most offers `/polyrepo:init` for a folder of repos, or sets up a teammate's clone. To load it only where you use it, turn it off for your user and on in the folder that holds your repos: `"enabledPlugins": {"polyrepo@polyrepo-harness": false}` in `~/.claude/settings.json`, and the same with `true` in that folder's `.claude/settings.local.json` (a project setting beats a user one, as [Claude Code's settings](https://code.claude.com/docs/en/settings) describe them; `/status` shows which apply). The agent's file tools can write that folder's settings file ([limits](gate.md#limits)), so also deny those writes ([hard isolation](gate.md#hard-isolation)). Claude Code reads project settings from the folder a session starts in, so a session started anywhere else, inside a service repo or the knowledge repo, then runs without the plugin and without the plan gate, though the hub's instructions still say a hook enforces it: always start in the workspace folder.

**Is the plan gate a sandbox?**
No, a guardrail. The file tools are checked exactly before they write; while the hooks run, approval comes only from your typed command; and git catches what shell commands changed at close (git-ignored files aside); the shell checks read plain commands only, and an MCP server's or another plugin's tool isn't checked at all. For hard isolation, add Claude Code's sandbox and permission rules: [limits](gate.md#limits).

**Can the agent approve its own plan?**
Not through the gate's own channels. While the hooks run, approval is recorded only from your typed `/polyrepo:approve`, by a hook that reads your prompt before the model does, and the gate blocks the plain ways around it. Without the hooks there is no gate at all. Either way an approval is bound to the task and to the plan text. What the agent can't do, and what stays outside a command-line check: [records and your approval](gate.md#records-and-your-approval) and [limits](gate.md#limits).

**Does it work for a team? For several teams?**
Yes: one hub per team, committed and reviewed like code; each person's active task stays local. Teams list each other's hubs as `peers`, which `/polyrepo:ask` searches but never writes, to answer cross-team questions. See [Teams](concepts.md#teams).

**Can my agent change another team's repos?**
Not with its file tools, in a session started in your workspace with its gate on ([what is covered](concepts.md#design-choices), "Each team changes its own repos"). Separately, Claude Code asks you first when the agent reads or edits outside the session's folders, where another team's workspace usually is. Name the change in your plan as a dependency on that team and agree it with them; their session makes it under their approval. Shell commands aren't read for this: a build or script could still write there, and the other team's git shows it.

**Can I turn the gate off for a quick fix?**
You don't need to: a bug fix or chore in one repo that changes no contract takes the [short form](workflow.md#stages-and-gates), a few lines of intent, its acceptance criteria and a short plan, with one stop for approval. Approval, the repo's tests and the independent review still apply. You (not the agent) can also set `gates.enforcePlan` to `false` in `hub/polyrepo.json`, which turns the plan gate off ([what that means](concepts.md#configuration)).

**Does it touch my checkouts? Can two tasks run at once?**
No. Each task builds in `.worktrees/<id>/<repo>` (a monorepo's unit: `.worktrees/<id>/<knowledge repo>/<unit>`) on branch `polyrepo/<id>`, only in the repos its plan names, so your checkouts stay as they are: close refuses while one changed since approval (a pull doesn't count). Each starts from the repo's base branch ([pull first](workflow.md#worktrees)). Two tasks can run at once: a parked task keeps its worktrees, and the gate keeps another task out of them. A new worktree needs its dependencies installed once. See [worktrees](workflow.md#worktrees).

**What test command does a repo without tests get?**
Approval needs one per repo, because it is what proves the repo still works. For a config or infrastructure repo, record the check that would catch a broken change: the gateway's own config check, `terraform validate`, a schema lint, or at least its build.

**How big can the system be?**
There is no fixed limit. For the demo's eight repos `init` took a few minutes ([measured](../examples/ticketing/polyrepo/)). At 10 repos or more, the `init` skill shows an estimate first and asks for your go-ahead. Repos are analysed in parallel, and each service page has a line budget ([budgets](workflow.md#learning-loop)), so the hub stays readable as the system grows; a task reads only the pages it needs. `refresh` re-analyses only repos whose HEAD moved. Approval reads every checkout in parallel.
- **A big graph.** The overview draws a small diagram per main flow; the whole system is the graph generated into the ecosystem map. Past Mermaid's default limits (50,000 characters or 500 edges) a renderer may not draw it: `query.py graph` says so when it nears them, and `/polyrepo:ask graph <repo>` draws the part within two hops of one repo, event or collection.
- **A long test suite.** `/polyrepo:verify` gives each test run the agent's longest shell timeout, 10 minutes. A suite that needs longer needs a faster command as the evidence (`workspace.py set-repo <repo> --test ...`, then approve again); run the full suite in CI.

**A hook didn't answer in time.**
Type `/polyrepo:approve` again or run the reviewer again; what each hook's limit is and what happens past it: [gate.md › What it checks](gate.md#what-it-checks).

**Does it send my code anywhere?**
polyrepo-harness's scripts make no network calls of their own and write only inside your workspace, apart from a temporary git index for the code fingerprint and, at a template update, temporary copies to merge, in your system's temp folder and deleted right after. `task.py run` executes the test commands you approved, which do whatever those commands do. Claude Code works with your code as it always does.

**Does it work with other AI tools?**
The knowledge does: it is plain Markdown with an `AGENTS.md` entry point. The automation (skills, hooks, subagents) is Claude Code specific.

**Does it check security?**
The independent reviewer checks every change for injection, missing authorization or validation, and secrets or personal data in code, logs and tests. That is a model's judgment. For a deterministic check, add a required extension, and close refuses until it passes. [`verify-secrets`](../examples/ticketing/polyrepo/hub/skills/verify-secrets/), in the ticketing and loyalty hubs, is a minimal example: a few patterns, and a line can opt out with a `secrets:allow` comment, so review those. For anything that matters, plug in a dedicated scanner, SAST or dependency audit the same way.

**Can we add our own steps or rules?**
Yes, in the hub, so the whole team gets them: a skill named `<step>-<what>` runs during that step, and a `RULE.md` joins `rules.md`. You decide which are required. See [team extensions](workflow.md#team-extensions).

**Existing system or a new one? Many repos or one?**
Both, and one repo is enough. On an existing system (brownfield), `init` maps the repos you have. For a new system (greenfield), run `init` in an empty folder: it sets up an empty hub, and the first task plans the repos (it refuses a folder of other files, your home folder or a folder inside a repo, and says why). The plan registers each new repo as planned and the gate scopes it from the start; after the first merge, `init` again maps the new repos and writes the system overview. A new repo in an existing system goes the same way, and refresh maps it after the merge. See [new repos](workflow.md#new-repos-greenfield).

**The hub says one thing and the code says another.**
The code wins. Run `/polyrepo:refresh <repo>`; `/polyrepo:status` lists pages whose repo moved since they were written.

**I updated the plugin. Does my hub need anything?**
(To update: [Install](../README.md#install).) Its templates (`workflow.md`, `tasks/_template/`, `CLAUDE.md`, `AGENTS.md`) are copies made by the version that wrote the hub; `hub/polyrepo.json` records that version and a hash of what each file was written from (`templates`).
- **An untouched template changed:** the session start writes the new one itself (`workspace.py doctor --update-templates`) and the agent tells you; commit the hub so the team gets it. When the hub recorded the same plugin version, the difference comes from another build of it, so the agent asks first.
- **A file your team changed** is never written over, committed or not: the same step merges the plugin's change into it, from the text the hub got (for each template a release changes, the plugin keeps the text the releases before had), so your team's lines stay. Where both changed the same lines, it writes nothing and prints the merge with conflict markers; the agent resolves it with you, writes the file and records it (`doctor --merged <file>`) so the file stops being named. A copy from a version the plugin keeps no text of is only noted, to merge by hand.
- **Templates from a newer plugin** (a teammate updated first): the agent asks you and updates the plugin itself, in effect from the next session, rather than the hub, so two versions don't swap them back and forth.
- **The rest of the setup:** ask the agent to run `workspace.py doctor`, which checks Python and git, the config, each repo's folder and test command, the peer hubs and the required extensions.

Next: [a real run](demo-run/).
