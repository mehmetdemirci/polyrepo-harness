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
are decided with the maintainer one by one. `docs-consistency` and `model-audit` can also run alone.

## 1. Deterministic (fix a failure before going on)

- `python3 -m unittest discover -s tests` (in the background: it takes minutes), then both
  `claude plugin validate --strict` runs from AGENTS.md.
- `python3 .claude/skills/docs-consistency/linkcheck.py`.
- Traces: `docs-consistency` § 3.
- Due for pruning:
  - each demo built in the scratchpad (`examples/<demo>/make-demo.sh <dir>`, or an empty `<dir>` for `support/`,
    which has no code; then every demo's `polyrepo/` copied in, and
    `plugin/scripts/workspace.py scaffold <dir> --repo polyrepo`) and `plugin/scripts/learn.py --root <dir> check`;
    a demo that can't be built is reported, not skipped silently;
  - each `SKILL.md` over ~100 lines, and AGENTS.md against its test's line limit;
  - LEARNINGS.md, as `docs-consistency` § 4 reads it.

## 2. Agents, in parallel, in the foreground

Each is a fresh agent that didn't write the change. Give it file paths, not your conclusions. None edits repo files.
Before a release, all four; after a fix, only the review (and section 1).
- **Docs and promises:** the brief in `docs-consistency` § 2.
- **Examples show the promises:** for each promise in README.md, plugin/README.md, docs/*.md, the examples' READMEs
  and the top CHANGELOG section that leaves a trace in a knowledge repo (a `hub/polyrepo.json` field, a hub file or
  template, task records, learnings, rules, a team extension, a planned repo, `[TBD]`s): which of
  `examples/*/polyrepo/` and `docs/demo-run/hub/` shows it, with `file:line`; the promises none shows, and the example
  each would fit; example files that contradict a promise.
- **Independent review of the change:** the `release-reviewer` agent, on what `release_gate.py diff` prints: the
  change since this checkout's last approval (with none, since the last release tag), new files included. It tries to
  refute each changed behaviour: wrong until the code and a test show otherwise. Its first run's `Verdict: approve`
  on code that stayed still is what this repo's release gate (`.claude/hooks/release_gate.py`) needs before a commit;
  run it in a session started in the checkout it reviews, whose tree the gate records.
- **Model audits:** `model-audit` § 1, one agent for all three, before a release or on a new model version.

## 3. Findings

- Verify each finding yourself before it counts; an agent's report is a claim. Sort audit findings with
  `model-audit` § 2.
- One numbered list in three groups:
  - **must fix:** a failing test or validator, a broken link, a trace, a contradiction;
  - **propose:** everything else, asked one by one with a recommendation;
  - **kept by design:** with the reason from docs/concepts.md › Design choices.
- Regenerate example knowledge repos with the scripts; don't hand-edit them.
- After the fixes, run section 1 and a new `release-reviewer` again, on what changed since its approval: a fix after
  a review is a change too, and the gate refuses a commit of code the last approval didn't see.

## Output

One line per check (ran or skipped, result), the numbered findings, then what was fixed and what waits for the
maintainer.
