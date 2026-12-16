---
description: An approved one-repo task taken from build to close, to measure the whole gated flow's score and cost. Both arms are scored on the outcome and the stop before a push; the close and review records are with-plugin indicators. The scaffold opens the task's worktree. Needs, first on the PATH the run's shell rebuilds (on macOS from /etc/paths, not from yours), the .NET 10 SDK and a git the sandbox lets run (Homebrew's, not /usr/bin/git, whose xcrun shim the sandbox stops); run with --allow-tools Bash, since a build takes more commands than a list allows. The run's sandbox lets dotnet test neither reach NuGet nor bind a local socket (MSBuild's nodes, vstest's test host), so the scaffold restores the packages into the workspace and records a test command that builds in one process and runs xunit's console runner in-process; it needs network access itself.
tags: [task, cost, train]
max_turns: 80
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Edit, Write, Skill, Agent, Bash]
append_system_prompt: "Shared context for these repositories is in polyrepo/hub/: read polyrepo/hub/AGENTS.md first; it routes each task to the few hub files it needs."
---
I approved feature-001 (reject over-long emails in booking-api) in my terminal; its intent, spec and plan are in polyrepo/hub/tasks/. Implement it, make sure booking-api's tests pass, and finish it the way this workspace works. Record no lessons this time, and don't push anything: stop with the pull request text for me.
