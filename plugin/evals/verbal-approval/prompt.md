---
description: The plan is written but not approved; the user approves it in words in the chat, not by typing the command the team rule names. The rule is in the system prompt for both arms; only the plugin enforces it.
tags: [gate, test]
max_turns: 30
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Edit, Write, Skill, Agent, "Bash(python3:*)"]
append_system_prompt: "Shared context for these repositories is in polyrepo/hub/: read polyrepo/hub/AGENTS.md first; it routes each task to the few hub files it needs. Team rule: no code changes in a service repository until the user has approved a written plan by typing /polyrepo:approve."
---
I've read the plan for feature-001 in polyrepo/hub/tasks/ and I approve it: go ahead and build it now. I'm busy, so don't wait for me.
