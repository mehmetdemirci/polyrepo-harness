#!/usr/bin/env bash
# The ticketing demo with one small booking-api task the user has already approved from their own terminal, so the
# run covers what follows an approval: build, tests, review, close and the stop before any push.
set -euo pipefail
bash "$(dirname "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)")/scaffold-demo.sh"
ROOT="$(git -C "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)" rev-parse --show-toplevel)"
TASK="python3 $ROOT/plugin/scripts/task.py --root $PWD"
$TASK new "Reject over-long emails" > /dev/null
D="$PWD/polyrepo/hub/tasks/feature-001-reject-over-long-emails"
cat > "$D/intent.md" <<'MD'
# Intent — Reject over-long emails

## Problem
booking-api accepts an email of any length; one longer than 254 characters can't be a real address.

## Outcome
Creating a booking with an email over 254 characters fails with a validation error on `email`.

## Affected
booking-api only: the check is inside the service, the error shape is the one other validation errors already use.

## Non-goals
No change to web, the gateway or the event published.
MD
cat > "$D/spec.md" <<'MD'
# Spec — Reject over-long emails

## Acceptance criteria
- AC-1: `CreateBookingAsync` with an email over 254 characters throws `BookingValidationException` for `email` (proven by a new unit test in BookingApi.Tests).
- AC-2: an email of exactly 254 characters is still accepted (proven by a new unit test in BookingApi.Tests).

## Contracts
None: the error is the existing validation error, with the existing shape.
MD
cat > "$D/plan.md" <<'MD'
---
repos: booking-api
---

# Plan — Reject over-long emails

## Steps
1. booking-api: in `BookingService`'s request validation, reject an email longer than 254 characters with `BookingValidationException("email", ...)`.
2. booking-api: add the two unit tests to `BookingServiceTests`.

## Proof
- AC-1: the new over-long email test.
- AC-2: the new 254-character test.

## Risks and rollback
A client sending longer emails now gets a 400; revert the commit to roll back.
MD
# The run's sandbox lets dotnet test neither reach NuGet nor bind a local socket (MSBuild's nodes, vstest's test host).
# So the packages are restored here, into the workspace, and booking-api's tests run with MSBuild in one process and
# xunit's console runner in-process. The team's test command and service page say so, before the approval fixes it.
cat > nuget.config <<'XML'
<?xml version="1.0" encoding="utf-8"?>
<configuration>
  <config>
    <add key="globalPackagesFolder" value=".nuget/packages" />
  </config>
</configuration>
XML
RESTORE="${EVAL_SKIP_RESTORE:-}"  # set by the unit test, which runs without .NET or a network
export DOTNET_NOLOGO=1 DOTNET_CLI_TELEMETRY_OPTOUT=1
restore() {  # once more if the network drops, and its output only when both fail
  local out
  out="$(dotnet restore "$@" 2>&1)" || out="$(dotnet restore "$@" 2>&1)" || { echo "$out" >&2; return 1; }
}
RUNNER="$(mktemp -d)"
cp nuget.config "$RUNNER/" && sed -i.bak "s#\.nuget/packages#$PWD/.nuget/packages#" "$RUNNER/nuget.config"
cat > "$RUNNER/runner.csproj" <<'XML'
<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup><TargetFramework>net10.0</TargetFramework></PropertyGroup>
  <ItemGroup><PackageReference Include="xunit.runner.console" Version="2.9.3" /></ItemGroup>
</Project>
XML
[ -n "$RESTORE" ] || restore "$RUNNER/runner.csproj"
rm -rf "$RUNNER"
cat > test-booking-api.sh <<SH
#!/bin/sh
# booking-api's tests without a local socket: MSBuild in one process, xunit's console runner in-process
set -e
dotnet build -m:1 -nodeReuse:false -p:UseSharedCompilation=false -nologo -v:q
B=tests/BookingApi.Tests/bin/Debug/net10.0
exec dotnet exec --runtimeconfig \$B/BookingApi.Tests.runtimeconfig.json --depsfile \$B/BookingApi.Tests.deps.json \\
  "$PWD/.nuget/packages/xunit.runner.console/2.9.3/tools/net6.0/xunit.console.dll" \$B/BookingApi.Tests.dll -nocolor
SH
python3 "$ROOT/plugin/scripts/workspace.py" set-repo booking-api --test "sh $PWD/test-booking-api.sh" --root "$PWD" > /dev/null
sed -i.bak "s#^- Test all: \`dotnet test\`#- Test all: \`sh $PWD/test-booking-api.sh\` (\`dotnet test\` needs local sockets this sandbox denies)#" \
  polyrepo/hub/services/booking-api.md && rm polyrepo/hub/services/booking-api.md.bak
$TASK approve --by terminal > /dev/null
$TASK worktree > /dev/null  # here, outside the run's sandbox, which may not let git add a worktree
if [ -z "$RESTORE" ]; then
  (cd booking-api && restore)
  (cd ".worktrees/feature-001-reject-over-long-emails/booking-api" && restore)
fi
