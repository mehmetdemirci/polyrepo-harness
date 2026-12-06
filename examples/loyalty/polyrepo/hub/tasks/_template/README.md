---
id: {{TASK_ID}}
title: {{TITLE}}
type: {{TYPE}}
owner: {{OWNER}}
created_at: {{DATE}}
---

# {{TITLE}}

Next step: <!-- one line, kept current; task.py writes it at new, approval, close, reopen, merge and drop; the first thing the next session reads -->

Where this task is: `task.py status`.

## Release
<!-- Filled after `task.py close`: one pull request per repo, as a set. Per repo the branch (`polyrepo/<id>`), commit message and PR text (linking intent, spec, plan, evidence, review and the other PRs), the merge order for contract changes, and rollback. Add each PR link once it is open; a reopen after PR review is noted here with its reason. -->

## Notes
<!-- Dead ends, decisions made on the way, corrections from the user (each becomes `learn.py add`). Links: ticket, PRs. -->
