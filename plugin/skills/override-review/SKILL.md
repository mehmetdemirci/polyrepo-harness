---
name: override-review
description: >-
  Overrules the independent reviewer's "changes requested" for the active polyrepo-harness task. Only the user can run it: a hook records the decision and the reason in review.json, for the code as it is now.
argument-hint: "<reason>"
disable-model-invocation: true
allowed-tools: Read Skill
---

# /polyrepo:override-review

The `UserPromptSubmit` hook has already handled this command before you read it:
- If its message says the review was overruled, invoke `polyrepo:verify` with the Skill tool; in it, note the user's reason in `verify.md` › Review in one line and go on at its step 6 (close). Any later code change voids the override, like any review.
- If it was refused or the usage was shown, tell the user what the message says.
- If there is no message, the plugin's hooks are not loaded: tell the user; nothing was recorded.

Never record a verdict yourself; the plan gate blocks writing `review.json`.
