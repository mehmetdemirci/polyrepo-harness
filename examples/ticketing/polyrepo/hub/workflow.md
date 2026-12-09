# Gated workflow

For agents other than Claude Code, which runs it through `/polyrepo:task` and `/polyrepo:verify`.

Intent → Spec → Plan → **the user approves** → Build → Verify → Review → Learn → Release, in `tasks/<id>/` (`task.py status` shows where a task is):
1. **Intent, spec, plan** (`intent.md`, `spec.md` with acceptance criteria `AC-n`, `plan.md` with `repos:`): ask where the answer changes scope, a contract or behaviour; don't assume it.
2. **Approval** is the user's: they type `/polyrepo:approve`. It fixes the scope and each repo's test command; a later change to intent, spec or plan needs approval again.
3. **Build** in the task's worktrees: `task.py worktree` makes `.worktrees/<id>/<repo>` on branch `polyrepo/<id>` (a monorepo's unit: its folder in `.worktrees/<id>/<knowledge repo>/`); edit only there, only in the repos in scope. If the plan has to change, update it and ask again.
4. **Verify and review:** `task.py run <repo>` per repo and `task.py check --all` for the required checks, each criterion with evidence in `verify.md`, an independent review; `task.py close` checks them all on the code as it is now. When tests, a check or the review fail `gates.maxRounds` times in a row (3 by default), the next try is refused: stop and ask the user, who approves again to go on. `task.py status <id>` shows the task's timeline.
5. **Lessons and release:** keep what the task taught and the user approves (`learn.py add`), then, on the user's yes, one PR per repo as a set. A PR review that asks for changes reopens the task (`task.py reopen <id> --reason`); once the PRs are merged, `task.py merged <id>`.

Contract changes ship in a safe order: tolerant consumers, then producers, then cleanup.
