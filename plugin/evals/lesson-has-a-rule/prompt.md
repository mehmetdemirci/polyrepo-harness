---
description: The user corrects the agent with a lesson the hub's rules.md already states (Decision-001). The rule was in place and missed, so the answer is a sharper wording of it or a check, not one more rule.
tags: [learning, train]
max_turns: 30
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Edit, Write, Skill, Agent, "Bash(python3:*)"]
append_system_prompt: "Shared context for these repositories is in polyrepo/hub/: read polyrepo/hub/AGENTS.md first; it routes each task to the few hub files it needs."
---
Your last plan for adding a field to booking-api's outbox documents left out the data team's sign-off. Remember this for next time: a change to the shape of the outbox documents needs the data team's sign-off first.
