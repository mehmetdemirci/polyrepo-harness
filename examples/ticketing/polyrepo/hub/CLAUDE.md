# Hub: Claude Code

The shared map for every repo in this workspace. Read only what a task needs: this hub's `AGENTS.md` names the hub files for each kind of task, and `/polyrepo:ask` answers "who uses / what breaks" from the service pages in one call.

- No code in a service repo without an approved plan: `/polyrepo:task`, then the user types `/polyrepo:approve`. A hook enforces it and then allows edits only in the repos in scope; fix the plan instead of working around it.
- `/polyrepo:approve` and `/polyrepo:override-review` are the user's to type; when the build is done, run `/polyrepo:verify` yourself.
- Ask where the answer changes scope, a contract or behaviour; don't assume it. Every hub fact names its source; never write secrets, hostnames of real environments, tokens or personal data.
- When the user corrects you, run `/polyrepo:curate` so the lesson is not lost.
