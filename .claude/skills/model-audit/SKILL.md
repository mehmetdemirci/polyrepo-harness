---
name: model-audit
description: >-
  Runs the audits Anthropic's "Unhobbling agent harnesses" recommends on polyrepo-harness: what in its prompts, skills
  and hooks was written for an older model and now only costs tokens or holds the model back. Use before each release
  (after docs-consistency), on a new model version, or when asked.
---

# model-audit

The article (https://claude.dev/blog/unhobbling-agent-harnesses/) names three audits. Each reports and proposes a
diff; none edits here. This skill runs them on this repo and turns what they find into decisions for the maintainer.

## 1. Run the audits

Invoke the `claude-api` ones with the Skill tool, the argument bare (a bare subcommand is what selects it), each in a
subagent so its report, not its reading, comes back:
- `/doctor prompt-audit`: this repo's own Claude Code setup (`CLAUDE.md`, `AGENTS.md`, `.claude/skills/`). Claude
  Code lets only the user start it: ask the maintainer to type it, and sort its findings with the others.
- `claude-api` with `prompt-audit`: what the plugin hands a model: `plugin/skills/*/SKILL.md` and `reference.md`,
  `plugin/agents/*.md`, `plugin/templates/hub/`, and the messages `plugin/scripts/*.py` print to the agent.
- `claude-api` with `harness-audit`: the hooks and scripts (`plugin/hooks/hooks.json`, `plugin/scripts/`).

If one isn't available in this session, say so and go on with the others.

## 2. Sort the findings

Verify each finding against the code before it counts; an audit's report is a claim. Then keep it apart by kind:
- **Keep, whatever the audit says:** what `docs/concepts.md` › Design choices says the hooks are for: boundaries,
  the approvals that are the user's, hard limits. A finding against one of these is reported, not proposed.
- **Propose:** text written for an older model (emphasis, repeated warnings, fixed counts that aren't a budget or a
  limit, steps the model now does unprompted), and harness code that works around a limit the model no longer has.
- **Drop:** a finding the code contradicts, or one that would break a sentence a test asserts (grep `tests/` first).

## 3. Decide with the maintainer

Show the proposals numbered, one line each with the file, what changes and why; ask which to apply, one by one, with
a recommendation. Then, for each one applied:
- follow AGENTS.md: a change to skills, hooks, the gate or templates is reviewed by a fresh agent, and every promise
  keeps its code and test;
- run the evals before and after when the change touches skills, hooks or templates (AGENTS.md says how, and that
  they cost money: ask first), and keep a change only if the score holds at a lower cost, or rises;
- add it to `CHANGELOG.md`.

## Output

Per audit: ran or not, findings verified, proposed, kept and dropped (one line each with why), and what the
maintainer chose.
