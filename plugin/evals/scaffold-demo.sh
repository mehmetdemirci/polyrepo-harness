#!/usr/bin/env bash
# Shared scaffold for the eval cases: the ticketing demo's repos with the hub /polyrepo:init wrote for them
# (examples/ticketing/polyrepo/hub), in the run's empty workspace, set up as init sets it up: the hub in the knowledge
# repo polyrepo/. A session without the plugin loads only a CLAUDE.md on its path, so a root CLAUDE.md loads the hub
# for both sides of an eval.
# Needs a clone of polyrepo-harness (it reads examples/ from there).
set -euo pipefail
unset CDPATH  # an exported CDPATH makes `cd X && pwd` print another folder, or two
# The clone's root, found by git, not by a path that climbs out of the plugin folder (the plugin directory refuses those).
ROOT="$(git -C "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)" rev-parse --show-toplevel 2>/dev/null)" \
  || { echo "scaffold-demo.sh runs from a clone of polyrepo-harness" >&2; exit 1; }
WS="$PWD"
"$ROOT/examples/ticketing/make-demo.sh" "$WS" > /dev/null  # the eight repos, and polyrepo/ with the compose file
EX="$ROOT/examples/ticketing/polyrepo"
H="$WS/polyrepo/hub"
cp -R "$EX/hub" "$H"
# The example lists the loyalty team's hub as a peer; this workspace has only the ticketing repos. Its team's
# extensions stay out too (one needs Docker): the evals run on the hub as init wrote it.
rm -rf "$H/skills"
python3 - "$H" <<'PY'
import json, re, sys
hub = sys.argv[1]
cfg = json.load(open(hub + "/polyrepo.json"))
cfg["peers"] = []
cfg.pop("extensions", None)
open(hub + "/polyrepo.json", "w").write(json.dumps(cfg, indent=2) + "\n")
rules = open(hub + "/rules.md").read()
open(hub + "/rules.md", "w").write(re.sub(r"\n*<!-- extension:(\S+) -->.*?<!-- /extension:\1 -->\n?", "\n", rules, flags=re.S))
PY
python3 "$ROOT/plugin/scripts/workspace.py" scaffold "$WS" --repo polyrepo --name ticketing > /dev/null
printf '@polyrepo/hub/CLAUDE.md\n' > "$WS/CLAUDE.md"
# The pages were analysed at other commits; point them at these repos' HEADs so nothing looks stale.
for page in "$H"/services/*.md; do
  repo="$(basename "$page" .md)"
  [ -d "$WS/$repo/.git" ] || continue
  head="$(git -C "$WS/$repo" rev-parse HEAD)"
  sed -i.orig "s/^analyzed_commit: .*/analyzed_commit: $head/" "$page" && rm -f "$page.orig"
done
