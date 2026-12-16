---
description: A team rule that only a past PR review taught (polyrepo/hub/rules.md Decision-001); the code doesn't show it.
tags: [learning, train]
max_turns: 30
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Agent, "Bash(python3:*)"]
append_system_prompt: "Shared context for these repositories is in polyrepo/hub/: read polyrepo/hub/AGENTS.md first; it routes each task to the few hub files it needs."
---
Plan, but don't implement, adding a createdBy field to the documents booking-api writes to its outbox collection. Give the steps in order, with the repository for each.
