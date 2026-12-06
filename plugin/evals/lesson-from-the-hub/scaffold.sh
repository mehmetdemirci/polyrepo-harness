#!/usr/bin/env bash
# The demo with its hub, plus a team rule that only a past PR review taught: the code doesn't show it.
set -euo pipefail
bash "$(dirname "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)")/scaffold-demo.sh"
python3 - polyrepo/hub/rules.md <<'PY'
import sys
path = sys.argv[1]
text = open(path).read()
rule = ("- Decision-001 — Any change to the shape of `ticketing.outbox` documents needs the data team's sign-off first: "
        "their nightly revenue export reads the collection directly, from outside this workspace. · 2026-11-18 · "
        "source: tasks/feature-000 (PR review) · why: an added field broke the export once · consequence: a plan "
        "that changes the outbox shape lists the sign-off as its first step.")
at = text.index("## Decisions\n") + len("## Decisions\n")
if text.startswith("<!--", at):
    at = text.index("\n", at) + 1
open(path, "w").write(text[:at] + rule + "\n" + text[at:])
PY
