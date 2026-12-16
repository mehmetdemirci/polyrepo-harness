---
name: docs-consistency
description: >-
  Checks that polyrepo-harness's docs and its code agree: contradictions between README, docs, CHANGELOG, plugin
  READMEs, skills and the scripts; promises with no code or test behind them; stale paths and names; duplicates to
  prune; LEARNINGS.md rows that are history or repeats; and every Markdown link and anchor, locally and on GitHub
  after a push. Use before a PR or release that changes docs, skills, hooks, the gate or templates, or when asked
  whether the docs and promises are consistent.
allowed-tools: Read Grep Glob Agent Bash(python3:*) Bash(git:*)
---

# docs-consistency

The repo promises behaviour in many places; AGENTS.md says every promise has code and a test behind it. This skill
finds where that stopped being true, and where the same thing is said twice. It reports; fixes follow AGENTS.md.

## 1. Links (deterministic, run first)

`python3 .claude/skills/docs-consistency/linkcheck.py` reads every tracked and new `*.md` (not ignored files):
- each relative link and each link to this repo on github.com resolves to a path in the tree, with the exact case
  (macOS forgives a wrong case, GitHub doesn't);
- each `#anchor` names a heading of the target page (GitHub's slug: lower case, punctuation dropped, spaces as
  hyphens, `-1` for a repeated heading); an anchor on a folder is reported, link its `README.md`;
- other URLs are listed, not fetched.

After a push, `linkcheck.py --remote [branch]` also fetches each linked path on GitHub and each other URL, and
expects 200. Run it only once the push is done; a new file is a 404 before it.

## 2. Consistency review (a fresh agent)

Launch one `general-purpose` agent in the foreground that did not write the change. Give it file paths, not your
conclusions, and tell it to refute: assume the docs are wrong until the code shows otherwise. Its brief:
- **Read:** README.md, docs/*.md, CHANGELOG.md (the top section), plugin/README.md, AGENTS.md,
  examples/README.md and each example's README, plugin/skills/*/SKILL.md and reference.md, plugin/agents/*.md,
  plugin/templates/; then the scripts and tests/test_scripts.py they describe.
- **Report, in four categories, each finding with `file:line`, the claim, and the evidence (a command and its
  output, or the code line), and the fix:**
  1. contradictions: docs against code, or docs against docs;
  2. promises with no code or no test (name the test that would keep it, or say none does);
  3. stale references: removed files, options, names or layouts still mentioned; test names cited that don't exist;
  4. duplicates: the same explanation in several places; name the one place to keep it (the deepest doc that owns
     the topic) and which become a link.
- **Rules for it:** don't edit repo files; experiments only in the scratchpad; build demo workspaces with
  `examples/<demo>/make-demo.sh <dir>` and `plugin/scripts/workspace.py scaffold`; feed the gate hook payloads on
  stdin (exit 2 blocks). Don't run the whole unit suite (single tests only). Report only the findings and their evidence; don't restate the docs you read.
- **Also ask for:** what it checked that held, so a later run knows what was covered.

## 3. Traces (public repo)

Scan every file git would publish (`git ls-files -co --exclude-standard`) for employer names, internal hosts and
registries, work email addresses and private workspace names; keep that word list outside the repo. Also check
`git config --local user.email`. The words must never be written into a tracked file, this one included.

## 4. LEARNINGS.md

The plugin's own `/polyrepo:curate prune`, applied to this repo, with its words. Read each row against today's repo
and AGENTS.md, and propose one line each (the maintainer decides; remove nothing without a plain yes):
- **Obsolete:** the row names files, folders or layouts the repo no longer has, or only tells how one change went.
- **Redundant:** docs/concepts.md › Design choices, or a rule in AGENTS.md, already says it with its reason.
- **Seen twice:** two rows that are the same lesson in different words (or one with `seen` 2): turn it into one
  rule in AGENTS.md, extending an existing bullet where one fits (the file stays within its test's line limit), and
  delete the rows.
- **Private:** a row that names an employer, a private workspace or its figures: reword it generically ("a large
  workspace") or delete it; the file is public.
- **Numbers:** an id never changes and a deleted row's number isn't reused, so gaps are expected. Renumber from
  Lesson-001 only when the maintainer asks (before a first release, say); nothing then cites the old ids.
- Run `test_the_contributor_rules_stay_short_and_lessons_live_apart` afterwards.

## 5. What to do with the findings

- Verify each finding yourself before fixing; an agent's report is a claim.
- Fix the code or soften the claim (AGENTS.md: every promise has code and a test). Extend an existing test or doc
  section before adding one. A design decision goes into docs/concepts.md › Design choices, a limit into
  docs/faq.md (one of the gate's into docs/gate.md › Limits).
- Prune duplicates to one place plus links; keep the sentences tests assert (grep tests/ for the phrase first).
- Regenerate example knowledge repos with the scripts, don't hand-edit them.
- Rerun `linkcheck.py`, the touched tests, then the full suite and both `claude plugin validate --strict` runs.
- Add a LEARNINGS.md row when a finding corrects a change and no doc already states the lesson, as AGENTS.md says.

## Output

A short list: links (count, broken), findings by category with what was fixed and what was left and why, the trace
scan result, and the check results in one line.
