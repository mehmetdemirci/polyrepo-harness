---
name: release-check
description: >-
  Runs every check the maintainer asks for on polyrepo-harness in one pass: tests and validators, links, traces, what
  is due for pruning, docs against code and promises, examples against promises, an independent review of the change,
  and the model audits. Use with the independent review of a change to skills, hooks, the gate, templates or docs, and
  when asked to check everything.
---

# release-check

One pass, one list. Cheap, deterministic checks first, then agents in parallel. It reports; fixes follow AGENTS.md and
are decided with the maintainer one by one. `docs-consistency` and `model-audit` still run on their own.

## 1. Deterministic (fix a failure before going on)

- `python3 -m unittest discover -s tests` (in the background: it takes minutes), then both
  `claude plugin validate --strict` runs from AGENTS.md.
- `python3 .claude/skills/docs-consistency/linkcheck.py`.
- Traces: `docs-consistency` § 3.
- Due for pruning:
  - each demo built in the scratchpad (`examples/<demo>/make-demo.sh <dir>`, its `polyrepo/` copied in, then
    `plugin/scripts/workspace.py scaffold <dir> --repo polyrepo`) and `plugin/scripts/learn.py --root <dir> check`;
    a demo that can't be built is reported, not skipped silently;
  - each `SKILL.md` over ~100 lines, and AGENTS.md against its test's line limit;
  - LEARNINGS.md, as `docs-consistency` § 4 reads it.

## 2. Agents, in parallel, in the foreground

Each is a fresh agent that didn't write the change. Give it file paths, not your conclusions. None edits repo files.
- **Docs and promises:** the brief in `docs-consistency` § 2.
- **Examples show the promises:** for each promise in README.md, plugin/README.md, docs/*.md, the examples' READMEs
  and the top CHANGELOG section that leaves a trace in a knowledge repo (a `hub/polyrepo.json` field, a hub file or
  template, task records, learnings, rules, a team extension, a planned repo, `[TBD]`s): which of
  `examples/*/polyrepo/` and `docs/demo-run/hub/` shows it, with `file:line`; the promises none shows, and the example
  each would fit; example files that contradict a promise.
- **Independent review of the change:** the diff since the last release tag, new files included. It tries to refute
  each changed behaviour: wrong until the code and a test show otherwise. The gate rules in AGENTS.md apply.
- **Model audits:** `model-audit` § 1, before a release, on a new model version, or when the change rewrites text a
  model reads (skills, agents, templates, hook messages). Otherwise skip them and say so.

## 3. Findings

- Verify each finding yourself before it counts; an agent's report is a claim. Sort audit findings with
  `model-audit` § 2.
- One numbered list in three groups:
  - **must fix:** a failing test or validator, a broken link, a trace, a contradiction;
  - **propose:** everything else, asked one by one with a recommendation;
  - **kept by design:** with the reason from docs/concepts.md › Design choices.
- Regenerate example knowledge repos with the scripts; don't hand-edit them.
- After the fixes, run section 1 again.

## Output

One line per check (ran or skipped, result), the numbered findings, then what was fixed and what waits for the
maintainer.
