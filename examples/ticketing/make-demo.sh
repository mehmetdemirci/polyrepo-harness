#!/usr/bin/env bash
# Turns each service folder of the ticketing demo into its own local git repo,
# side by side in a target directory, plus a repo polyrepo/ that holds only the shared
# docker-compose.yml, as a team keeps one beside its services. /polyrepo:init there, with
# the knowledge repo's default name, makes that repo the knowledge repo:
#
#   <target>/
#     polyrepo/docker-compose.yml
#     web/  api-gateway/  booking-api/  event-publisher/  notification-service/
#     e2e-tests/  functional-tests/  load-tests/      (regression, functional and load test suites)
#
# Usage: ./make-demo.sh [--force] [target-dir]     (default target: $HOME/polyrepo-demo/ticketing)
set -euo pipefail
unset CDPATH  # an exported CDPATH makes `cd X && pwd` print another folder, or two

SERVICES=(web api-gateway booking-api event-publisher notification-service e2e-tests functional-tests load-tests)
SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

usage() {
  cat <<USAGE
Usage: $(basename "$0") [--force] [target-dir]

Creates one independent git repository per service under target-dir
(default: \$HOME/polyrepo-demo/ticketing), and a repo polyrepo/ with docker-compose.yml.

  --force   replace service folders / polyrepo/ that already exist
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
TARGET="${TARGET:-$HOME/polyrepo-demo/ticketing}"

command -v git >/dev/null || { echo "git is required" >&2; exit 1; }
mkdir -p "$TARGET"
TARGET="$(cd "$TARGET" && pwd)"

if [[ "$TARGET" == "$SRC_DIR" || "$TARGET" == "$SRC_DIR"/* ]]; then
  echo "Target must be outside $SRC_DIR" >&2
  exit 1
fi

# Refuse up front (before touching anything) unless --force.
existing=()
for svc in "${SERVICES[@]}"; do
  [[ -e "$TARGET/$svc" ]] && existing+=("$TARGET/$svc")
done
[[ -e "$TARGET/polyrepo" ]] && existing+=("$TARGET/polyrepo")
if (( ${#existing[@]} > 0 )) && (( ! FORCE )); then
  echo "Refusing to overwrite existing paths (use --force):" >&2
  printf '  %s\n' "${existing[@]}" >&2
  exit 1
fi

GIT=(git -c user.name="polyrepo demo" -c user.email="demo@example.com" -c commit.gpgsign=false -c init.defaultBranch=main)

for svc in "${SERVICES[@]}"; do
  dest="$TARGET/$svc"
  rm -rf "$dest"
  mkdir -p "$dest"
  # Copy sources without build output / dependencies.
  (cd "$SRC_DIR/$svc" && tar -cf - \
      --exclude=node_modules --exclude=dist --exclude=bin --exclude=obj \
      --exclude=test-results --exclude=playwright-report --exclude=TestResults \
      --exclude=.DS_Store --exclude=.git .) \
    | (cd "$dest" && tar -xf -)

  "${GIT[@]}" -C "$dest" init -q -b main
  "${GIT[@]}" -C "$dest" add -A
  "${GIT[@]}" -C "$dest" commit -q --no-verify -m "Initial commit of $svc"
  echo "  created repo $dest ($(git -C "$dest" ls-files | wc -l | tr -d ' ') files)"
done

# The compose file's repo: only the file, without what /polyrepo:init wrote next to it.
rm -rf "$TARGET/polyrepo"
mkdir -p "$TARGET/polyrepo"
cp "$SRC_DIR/polyrepo/docker-compose.yml" "$TARGET/polyrepo/"
"${GIT[@]}" -C "$TARGET/polyrepo" init -q -b main
"${GIT[@]}" -C "$TARGET/polyrepo" add -A
"${GIT[@]}" -C "$TARGET/polyrepo" commit -q --no-verify -m "Initial commit of the stack's compose file"
echo "  created repo $TARGET/polyrepo (docker-compose.yml)"

cat <<DONE

Done: ${#SERVICES[@]} repositories and polyrepo/ in $TARGET

  Run the stack:     cd "$TARGET/polyrepo" && docker compose up -d --build
  Open the app:      http://localhost:8080   (API gateway: http://localhost:8000)
  Try polyrepo-harness: cd "$TARGET" && claude   then   /polyrepo:init ticketing
DONE
