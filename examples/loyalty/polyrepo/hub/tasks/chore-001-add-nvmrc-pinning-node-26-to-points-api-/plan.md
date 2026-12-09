---
repos: points-api, points-worker
---
# Plan — add .nvmrc pinning Node 26 to points-api and points-worker

## Scope
points-api and points-worker, one new file each. No `rules.md` decisions touched.

## Steps
1. `task.py worktree`.
2. points-api: add `.nvmrc` containing `26`.
3. points-worker: add `.nvmrc` containing `26`.

Test commands (from `hub/polyrepo.json`): `npm test` in each repo.

## Proof
- AC-1: `.nvmrc` in points-api reads `26`; `npm test` passes there.
- AC-2: `.nvmrc` in points-worker reads `26`; `npm test` passes there.

## Risks and rollback
Negligible; `.nvmrc` is read only by version managers. Rollback: delete the files.

## Open questions

## Deviations
