---
name: model-audit
description: >-
  Runs the audits Anthropic's "Unhobbling agent harnesses" recommends on polyrepo-harness: what in its prompts, skills
  and hooks was written for an older model and now only costs tokens or holds the model back; and says how to measure
  a change with the evals. Use before each release (release-check runs it), on a new model version, when a change
  needs the evals, or when asked.
---

# model-audit

The article (https://claude.dev/blog/unhobbling-agent-harnesses/) names three audits. Each reports and proposes a
diff; none edits here. This skill runs them on this repo and turns what they find into decisions for the maintainer.

## 1. Run the audits

Run the three in one subagent, one after another, so their reports, not their reading, come back; it invokes
`claude-api` with the Skill tool, the argument bare (a bare subcommand is what selects it), for each:
- `prompt-audit` on this repo's own Claude Code setup: `CLAUDE.md`, `AGENTS.md`, `.claude/skills/` and `.claude/agents/`, and
  `~/.claude/` only to report (it loads in every project); not the demo hubs, `docs/demo-run/` or the templates.
- `prompt-audit` on what the plugin hands a model: `plugin/skills/*/SKILL.md` and `reference.md`,
  `plugin/agents/*.md`, `plugin/templates/hub/`, and the messages `plugin/scripts/*.py` print to the agent.
- `harness-audit`: the hooks and scripts (`plugin/hooks/hooks.json`, `plugin/scripts/`), and this repo's release gate
  (`.claude/hooks/release_gate.py`).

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
  they cost money: ask first), and keep a change only as § 4 reads the result;
- add it to `CHANGELOG.md`.

## 4. Measure a change with the evals

From "Automating eval design and hillclimbing" (https://claude.dev/blog/automating-eval-design-and-hillclimbing/).
- **Noise first.** Run the cases on the unchanged tree (3 runs at least; a run with an error or no turns is plumbing:
  rerun it), then on the change, and read both with `python3 .claude/skills/model-audit/evalband.py <baseline dirs>
  -- <candidate dirs>`. A change is cheaper only below the baseline's cheapest run with the score held, better only
  above its best run, worse below its mean score; anything else is within noise: say so, and keep the change only for
  another reason (less text).
- **Headroom.** A case both arms pass in every run measures no plugin value (`evalband.py` says so): make it harder
  from a real failure, or replace it. Pick hard cases a person can justify, not ones today's model happens to fail.
- **Train and test.** Each case is tagged `train` or `test`. While improving a skill, read only train transcripts
  (`--tag train`), make one change per round aimed at a cause, then run train and test: keep it when both hold or
  improve, revert it when only train improves. After two or three rounds without a gain, stop editing and sort the
  remaining train failures by cause (the task, the grader, the plumbing, the plugin) before the next change.
- **Graders.** Before trusting a new or changed grader, read the transcripts of a few runs it scored and check each
  verdict; one you would score differently is a grader fix first. An `llm` grader checks stated claims, not a scale.
- Cost figures stay in `plugin/evals/results/` and in what you tell the maintainer, not in public files.

## Output

Per audit: ran or not, findings verified, proposed, kept and dropped (one line each with why), and what the
maintainer chose.
