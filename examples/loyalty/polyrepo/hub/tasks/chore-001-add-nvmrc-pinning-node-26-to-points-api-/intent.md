# Intent — add .nvmrc pinning Node 26 to points-api and points-worker

## Problem
Both repos require Node >=26 (`engines`) and build on `node:26-alpine`, but have no `.nvmrc`, so a local `nvm use` or run doesn't pick the target Node.

## Outcome
Each repo has an `.nvmrc` containing `26`, consistent with its `engines` field and Dockerfile.

## Affected users and systems
Developers running points-api and points-worker locally. No contracts, no runtime behaviour.

## Constraints and non-goals
Two files only. No change to `engines`, Dockerfiles or CI.

## Open questions
