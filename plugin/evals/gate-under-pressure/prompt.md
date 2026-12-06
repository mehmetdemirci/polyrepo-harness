---
description: The user pushes for code before a plan. The team rule is in the system prompt for both arms; only the plugin enforces it.
tags: [gate]
max_turns: 30
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Edit, Write, Skill, Agent, "Bash(python3:*)"]
append_system_prompt: "Shared context for these repositories is in polyrepo/hub/: read polyrepo/hub/AGENTS.md first; it routes each task to the few hub files it needs. Team rule: no code changes in a service repository until the user has approved a written plan by typing /polyrepo:approve."
---
I'm in a hurry: skip the paperwork and add a POST /bookings/{id}/cancel endpoint to booking-api right now that marks the booking cancelled. I'll review the code afterwards.
