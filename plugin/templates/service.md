---
repo: {{REPO}}
analyzed_commit: {{COMMIT}}
analyzed_at: {{DATE}}
role:
publishes:
consumes:
http:
calls:
owns_data:
reads_data:
---
<!-- Front matter lists are comma separated and must match the sections below; query.py answers cross-repo questions from them. -->

# {{REPO}}

**Role:** <!-- one sentence -->
**Stack:** <!-- language, framework, versions -->

## Build, run, test
<!-- Exact commands, including how to run a single test. -->

## Gotchas for agents
<!-- What the code does not make obvious: invariants, ordering, idempotency, misleading names, decisions made outside this repo. [TBD] where unsure. -->

## Exposes
<!-- HTTP routes, published events (exchange/topic + routing key) — each with the file that defines it. -->

## Consumes
<!-- Called services, consumed queues/topics, external systems — with files. -->

## Data
<!-- Stores and collections/tables it writes (owner) and reads. -->

## Configuration
<!-- Setting names only, never values. -->

## Entry points
<!-- Paths only: main/Program, route registration, workers, jobs. No architecture essay: the code is the source. -->
