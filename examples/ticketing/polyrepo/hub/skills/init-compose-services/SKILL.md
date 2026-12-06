---
name: init-compose-services
description: >-
  At the end of /polyrepo:init, ties the knowledge repo's docker-compose.yml to the hub: each service it builds
  maps to a registered repo, and that repo's page names its compose service. Runs in /polyrepo:init.
allowed-tools: Read Grep Edit
---

# init-compose-services

A polyrepo extension of the ticketing team: `/polyrepo:init` runs it at the end, because its name starts with `init-`. The stack's compose file belongs to no service, so it lives in the knowledge repo, where no analyst reads it. This step ties it to the service pages.

1. Read `docker-compose.yml` at the top of the knowledge repo, the folder above the hub. No such file: report "no compose file" and stop.
2. For each service with a `build:`, the repo is its context's last folder (`"${TICKETING_ROOT:-..}/booking-api"` → `booking-api`), with its `target` if it has one.
3. Check each against the hub:
   - The repo is in `hub/polyrepo.json` `repos`. If not, add a `[TBD]` to Known unknowns in `hub/system/overview.md`.
   - Its service page names the compose service (`notification-api` for the `api` target of notification-service). If not, add one line where the page says how it runs, with its source: `polyrepo/docker-compose.yml:<line>`.
4. A service without `build:` (`mongo`, `rabbitmq`) is infrastructure: the pages that connect to it should use the host name the compose file gives it. A mismatch is a `[TBD]`.
5. Report in a few lines: services matched, lines added, `[TBD]`s.
