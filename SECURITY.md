# Security

## Supported versions

Only the latest release gets fixes.

## What to report privately

polyrepo promises a gate, so a way past it is a security bug:

- editing service code with the file tools before the user approves the plan, or recording an approval without the user's prompt or terminal
- writing `evidence.json`, `review.json`, the approval or other records that only polyrepo's scripts and hooks write, with the file tools or a plain shell write that names them
- pushing before close, or pushing a closed task's branch with code close didn't see, with a plain `git push` or `gh pr`
- a hook that crashes or exits 0 in a way that opens the gate
- polyrepo itself sending hub or repo content anywhere

## Known limits

It is a guardrail, not a sandbox. These are documented, not bugs, so an ordinary issue is fine:

- shell commands aren't read for writes to code; git catches those at close, git-ignored files aside
- with no task active, a push from a repo's checkout is checked when it names a task's branch (`polyrepo/<id>`) or the repo is one a closed task built in place: another branch made there isn't
- the block on writing into another team's workspace covers file tools only, in a session started in your workspace; their git shows what a shell command changed there
- the evidence beside a criterion is the agent's, checked by the reviewer
- a user who turns the hooks off, or edits the plugin, turns the gate off
- the shell checks read plain commands only, and Claude Code's own settings files and the tools of MCP servers and other plugins aren't checked; each limit, by class, is in [the limits](docs/gate.md#limits)
- a hook input the gate can't parse, or a plan gate check that doesn't answer within its 60-second timeout, lets the call through (an approval or review past its own limit is not recorded)

More in [the FAQ](docs/faq.md) and [the design choices](docs/concepts.md#design-choices).

## How to report

Use GitHub's private vulnerability reporting: this repository's **Security** tab, then **Report a vulnerability**. Please don't open a public issue for a way past the gate.

This is a one-person project: expect a first reply within a week, and a fix in the next release, credited in the GitHub security advisory if you want.
