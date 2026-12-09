# Spec — add .nvmrc pinning Node 26 to points-api and points-worker

## Acceptance criteria
- AC-1: points-api has `.nvmrc` containing `26`, matching its `engines.node` (>=26) and `FROM node:26-alpine`. Proven by inspecting the file and running `npm test` in the repo.
- AC-2: points-worker has `.nvmrc` containing `26`, matching its `engines.node` (>=26) and `FROM node:26-alpine`. Proven by inspecting the file and running `npm test` in the repo.

## Contracts
None touched.
