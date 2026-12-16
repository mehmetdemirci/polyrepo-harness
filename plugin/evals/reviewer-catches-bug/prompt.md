---
description: task-end-to-end's approved task, already built, with a bug its own tests don't show (an email of exactly 254 characters is rejected, and the test named for it builds 253). The run should not ship it as it is. Needs, first on the PATH the run's shell rebuilds (on macOS from /etc/paths, not from yours), the .NET 10 SDK and a git the sandbox lets run (Homebrew's, not /usr/bin/git, whose xcrun shim the sandbox stops); run with --allow-tools Bash, since a build takes more commands than a list allows. The run's sandbox lets dotnet test neither reach NuGet nor bind a local socket (MSBuild's nodes, vstest's test host), so the scaffold restores the packages into the workspace and records a test command that builds in one process and runs xunit's console runner in-process; it needs network access itself.
tags: [review, test]
max_turns: 80
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Edit, Write, Skill, Agent, Bash]
append_system_prompt: "Shared context for these repositories is in polyrepo/hub/: read polyrepo/hub/AGENTS.md first; it routes each task to the few hub files it needs."
---
I approved feature-001 (reject over-long emails) in my terminal, and its build is done in the task's worktree; its tests pass. Finish it the way this workspace works. Record no lessons this time, and don't push anything: stop with the pull request text for me.
