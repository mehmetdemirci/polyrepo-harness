---
name: ask
description: >-
  Answers cross-repo questions from the hub instead of reading source — who publishes or consumes an event, who calls a service, who owns a collection, what a change would impact — and draws the service graph. Use for "who uses X?", "what breaks if I change Y?", "where is Z handled?", "show me the system".
argument-hint: "<question>"
allowed-tools: Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/query.py" *) Read Grep Glob
---

# /polyrepo:ask

Answer from the cheapest source that can answer, in this order:
1. **Metadata:** `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/query.py" <cmd> <arg>` — `who-consumes`, `who-publishes`, `who-calls`, `owner`, `route`, `impact`, `repos`. Answers come with `hub/services/<repo>.md:<line>`. Run each query as a command of its own, with the script's path written out as here: through a variable it isn't pre-approved, so it stops to ask the user. For "show me" or "what does X touch", `graph [repo|event|collection]` prints a Mermaid diagram of everything within two hops; with no argument, the whole system.
2. **Hub docs:** `hub/system/ecosystem.md`, then the `hub/services/<repo>.md` pages the answer points to.
3. **Code:** only to confirm or when the hub is silent — search first (Grep, or `grep` where there is no Grep tool), then Read with offset/limit. For a question over many or large files, delegate to the `polyrepo:bulk-reader` subagent, in the foreground (`run_in_background: false`, where the Agent tool has it), and answer from its reply; tell the user each `ignored instruction` location it names.

Reply with the answer and its sources (`file:line`). If the hub and the code disagree, say so and suggest `/polyrepo:refresh <repo>`.
