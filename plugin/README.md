# polyrepo

A Claude Code plugin for systems built from many repositories, existing (brownfield) or new (greenfield). It gives the agent one map of the whole system, takes every change through a gated workflow where only you approve the plan, and keeps the lessons you teach it. What it keeps is plain Markdown and JSON in the hub, in one more repo next to yours, the knowledge repo (or in your monorepo).

```bash
claude plugin marketplace add mehmetdemirci/polyrepo-harness
claude plugin install polyrepo@polyrepo-harness
```

Run `claude` in the folder that holds your repos, then `/polyrepo:init`. To update: `claude plugin marketplace update polyrepo-harness`, `claude plugin update polyrepo@polyrepo-harness`, and a new session. Full documentation, a demo system and a recorded run: [github.com/mehmetdemirci/polyrepo-harness](https://github.com/mehmetdemirci/polyrepo-harness).

## Commands

`/polyrepo:init`, `/polyrepo:ask`, `/polyrepo:task`, `/polyrepo:approve`, `/polyrepo:verify`, `/polyrepo:curate`, `/polyrepo:reopen`, `/polyrepo:override-review`, `/polyrepo:refresh`, `/polyrepo:status`.

Only you type `/polyrepo:approve` and `/polyrepo:override-review`: a hook records them from your prompt, never on the model's initiative ([how approval works](https://github.com/mehmetdemirci/polyrepo-harness/blob/main/docs/workflow.md#how-approval-works)). Only you type `/polyrepo:init` and `/polyrepo:reopen` too, since Claude doesn't start them itself; the agent starts `/polyrepo:verify` once the build is done, and it stops for the lessons and before any push; when you give the agent a PR review's comments, it can reopen the task with `task.py reopen`.

## What it runs

Python 3.8+ scripts from its `scripts/` folder, standard library only, on your machine:

- **Hooks:** `session_context.py` at session start (where things stand, and the setup it does itself: [FAQ](https://github.com/mehmetdemirci/polyrepo-harness/blob/main/docs/faq.md)); `plan_gate.py` before each file write or shell command, and before a prompt is scheduled (blocks code edits until you approve a plan, and only lets the plan's repos change); `approve_prompt.py` on each prompt you type (records `/polyrepo:approve`, `/polyrepo:override-review` and `/polyrepo:reopen`); `review_record.py` when its reviewer subagent starts and stops (notes the code it reads, records the verdict), and after the Agent call that ran it (tells the agent what it recorded).
- **Skills** run `task.py`, `workspace.py`, `learn.py` and `query.py`, and three subagents: `service-analyst`, `bulk-reader` and `reviewer`. The skills pre-approve these scripts and git's `status`, `log`, `diff` and `rev-parse` (`allowed-tools`, patterns that don't check git's options), so they run without a permission prompt. Claude Code ends a skill's pre-approval when a new turn starts, so the skills wait for their subagents where Claude Code lets them; after you answer a skill's question, a script may still ask once.
- **Git:** `init` (the knowledge repo); `worktree add`, `prune` and `remove` (a task's worktrees, on a `polyrepo/<id>` branch in each repo it changes); `update-ref` (the code close saw, kept as `refs/polyrepo/released/<id>` in each repo until the task is merged, dropped or reopened); read-only commands such as `rev-parse`, `ls-files`, `merge-base`, `check-ignore` and `config --get`; a fingerprint of each repo's files (`read-tree`, `add` and `write-tree` into a temporary index, so your staging area stays as it is); and `merge-file` on temporary copies when `doctor --update-templates` merges a template into the hub's edited copy. The scripts never commit or push.
- **Your commands:** each repo's test command and the team's required checks, run by `task.py run` and `task.py check` in your shell. They are fixed when you approve the plan and shown to you there; a change counts only once you approve again.

## What it reads

Your repos and the hub; outside a workspace, the folder a session starts in (its subfolders' names, to offer `/polyrepo:init`, and a cloned knowledge repo's `hub/polyrepo.json`, to set it up); the hubs of other teams you list as `peers` in the hub's `polyrepo.json` (read only); your git `user.name`, recorded as the approver; and the reviewer subagent's transcript under `~/.claude`, to record its verdict.

## What it writes

The knowledge repo (`polyrepo/` unless you name it otherwise; `git init` if it is new): its `hub/` folder, `CLAUDE.md`, `AGENTS.md`, `.gitignore` and the marker `.polyrepo.json` (an existing `CLAUDE.md` only gets one import line, an existing `.gitignore` one line for the marker); an `AGENTS.md` at the workspace root only if you ask for one; links in `.claude/skills/` to the team's extensions, which it copies into `hub/skills/` (re-adding one replaces its copy); task worktrees in `.worktrees/`; in a teammate's clone of the knowledge repo, the session start writes the marker and links by itself, and reports any file the team shares that it changed; in each repo a task changes, a ref to the code close saw (`refs/polyrepo/released/<id>`). A pointer `CLAUDE.md` in a service repo only if you say yes. Your checkouts change only through the tasks you approve.

## What it sends

Nothing. The plugin makes no network calls and has no telemetry. In `/polyrepo:verify`, after a task closes and only on your yes, the agent commits, pushes to your git remotes and opens the pull requests; a hook blocks pushes from a task's repos before close.

## License

MIT: [LICENSE](https://github.com/mehmetdemirci/polyrepo-harness/blob/main/LICENSE).
