#!/usr/bin/env bash
# Puts the loyalty team's code into one local git repo, polyrepo/, in a target directory: its services as
# folders, with the shared docker-compose.yml and smoke.sh. /polyrepo:init there makes it the knowledge repo
# (setup 1, a monorepo: each service folder a unit of scope).
#
#   <target>/
#     polyrepo/
#       docker-compose.yml  smoke.sh
#       points-worker/  points-api/
#
# Usage: ./make-demo.sh [--force] [target-dir]     (default target: $HOME/polyrepo-demo/loyalty)
set -euo pipefail
unset CDPATH  # an exported CDPATH makes `cd X && pwd` print another folder, or two

SERVICES=(points-worker points-api)
SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

usage() {
  cat <<USAGE
Usage: $(basename "$0") [--force] [target-dir]

Creates one git repository, polyrepo/, under target-dir (default: \$HOME/polyrepo-demo/loyalty)
holding every service as a folder, with docker-compose.yml and smoke.sh.

  --force   replace a polyrepo/ folder that already exists
  -h        show this help
USAGE
}

FORCE=0
TARGET=""
for arg in "$@"; do
  case "$arg" in
    --force) FORCE=1 ;;
    -h|--help) usage; exit 0 ;;
    -*) echo "Unknown option: $arg" >&2; usage >&2; exit 2 ;;
    *)
      if [[ -n "$TARGET" ]]; then echo "Only one target-dir allowed" >&2; exit 2; fi
      TARGET="$arg" ;;
  esac
done
TARGET="${TARGET:-$HOME/polyrepo-demo/loyalty}"

command -v git >/dev/null || { echo "git is required" >&2; exit 1; }
mkdir -p "$TARGET"
TARGET="$(cd "$TARGET" && pwd)"

if [[ "$TARGET" == "$SRC_DIR" || "$TARGET" == "$SRC_DIR"/* ]]; then
  echo "Target must be outside $SRC_DIR" >&2
  exit 1
fi

REPO="$TARGET/polyrepo"
# Refuse up front (before touching anything) unless --force.
if [[ -e "$REPO" ]] && (( ! FORCE )); then
  echo "Refusing to overwrite an existing path (use --force):" >&2
  echo "  $REPO" >&2
  exit 1
fi

GIT=(git -c user.name="polyrepo demo" -c user.email="demo@example.com" -c commit.gpgsign=false -c init.defaultBranch=main)

rm -rf "$REPO"
mkdir -p "$REPO"
for svc in "${SERVICES[@]}"; do
  dest="$REPO/$svc"
  mkdir -p "$dest"
  # Copy sources without build output / dependencies.
  (cd "$SRC_DIR/polyrepo/$svc" && tar -cf - \
      --exclude=node_modules --exclude=dist --exclude=bin --exclude=obj \
      --exclude=test-results --exclude=playwright-report --exclude=TestResults \
      --exclude=.DS_Store --exclude=.git .) \
    | (cd "$dest" && tar -xf -)
  echo "  copied $svc into $REPO/$svc"
done

cp "$SRC_DIR/polyrepo/docker-compose.yml" "$SRC_DIR/polyrepo/smoke.sh" "$REPO/"
"${GIT[@]}" -C "$REPO" init -q -b main
"${GIT[@]}" -C "$REPO" add -A
"${GIT[@]}" -C "$REPO" commit -q --no-verify -m "Initial commit of the loyalty services"
echo "  created repo $REPO ($(git -C "$REPO" ls-files | wc -l | tr -d ' ') files)"

cat <<DONE

Done: ${#SERVICES[@]} services in one repo, $REPO

  Run the stack:     cd "$REPO" && docker compose up -d --build
  Points API:        http://localhost:8101/points/<email>   (start the ticketing stack first)
  Try polyrepo-harness: cd "$TARGET" && claude   then   /polyrepo:init   (setup 1: polyrepo/ becomes the knowledge repo)
DONE
