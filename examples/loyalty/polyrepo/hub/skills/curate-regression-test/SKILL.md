---
name: curate-regression-test
description: >-
  While /polyrepo:curate drafts lessons, names for each lesson from a bug or a review finding the test in its unit
  that would have caught it, so a lesson leads to a check, not only a sentence. Runs in /polyrepo:curate.
allowed-tools: Read Grep
---

# curate-regression-test

A polyrepo extension of the loyalty team: `/polyrepo:curate` runs it with the lesson drafts, because its name starts with `curate-`. A lesson is read by the next task; a test runs on every task. This step proposes the test, and the user decides.

1. Take this run's lesson drafts. Skip the ones that don't come from a bug, a failed check or a review finding.
2. For each, find its unit (`points-worker` or `points-api`) and name the test that would have failed: the file in the unit's `test/`, the case, and its input (for the once-per-booking rule, a `booking.created` delivered twice).
3. If that test exists already and passes, say so: the lesson may be about something else.
4. Add one line under the draft, `Test: <unit>/test/<file>: <case>`, and offer it as a task: `/polyrepo:task <title> --type chore`. Curate changes no code, so don't write the test here.
5. Report: drafts with a test, and the ones without one and why.
