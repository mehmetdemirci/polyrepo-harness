---
name: verify-secrets
description: >-
  Checks each repo a polyrepo task changed for secrets in code, config and tests (keys, tokens,
  passwords, connection strings with credentials). Runs during /polyrepo:verify, before the review.
allowed-tools: Bash(python3 *skills/verify-secrets/scan.py *) Read Grep
---

# verify-secrets

A polyrepo extension: `/polyrepo:verify` runs it because its name starts with `verify-`.

1. If it is a required check of the task (`task.py status` lists it), `/polyrepo:verify` records it with `task.py check verify-secrets`. Otherwise run `python3 <hub>/skills/verify-secrets/scan.py <repo>` for each scoped repo, where `<hub>` is the hub folder the session start names (`polyrepo/hub` unless the knowledge repo has another name), and note the result in `verify.md` › Checks.
2. For each finding, read the line. A real secret moves out of the code into configuration read from the environment, with a placeholder in the committed file. Then run the check again.
3. A test fixture that only looks like a secret may stay, with a `secrets:allow` comment saying why. Show the user each one you allow.

Never print a secret's value in chat, in `verify.md` or in a PR text: cite `repo/path:line` only.
