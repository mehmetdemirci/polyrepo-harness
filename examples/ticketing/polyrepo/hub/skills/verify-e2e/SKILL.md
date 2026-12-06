---
name: verify-e2e
description: >-
  Runs the ticketing system's Playwright API and UI suites against the full Docker Compose stack, so a
  task's behaviour is proven end to end, not only type-checked. Runs during /polyrepo:verify.
allowed-tools: Bash(docker compose *) Read
---

# verify-e2e

A polyrepo extension for the ticketing demo. The e2e-tests repo's suites need every service running, so its own test command (if one is recorded) can't prove much without the stack.

1. Ask the user before starting the stack: it builds and runs nine containers.
2. Prerequisites, once per machine: Docker and Node 26; in `e2e-tests/`, `npm ci` and `npx playwright install chromium`. If the task changes e2e-tests, run `npm ci` in its worktree too (`.worktrees/<id>/e2e-tests`).
3. If it is a required check of the task, `/polyrepo:verify` records it with `task.py check verify-e2e`, which runs the approved command once in the task's view, `.worktrees/<id>/`: it starts the knowledge repo's compose file (`{hub}/../docker-compose.yml`) with `TICKETING_ROOT` set to the view, so `--build` builds the task's code, then runs the API and UI suites. Otherwise run the same steps and cite the output in `verify.md`.
4. A failure is evidence. Read the failing test and the service logs (`docker compose logs <service>` in the knowledge repo, the compose file's folder, with the same `-p <project>` as the check's command if it names one), fix it in Build, and run it again.
5. When done, run `docker compose down` in the knowledge repo, with the check's `-p <project>` if it has one, unless the user wants the stack kept up.
