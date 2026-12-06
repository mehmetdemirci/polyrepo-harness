---
repos: web, e2e-tests
---
# Plan — The book page says "1 seats left" when one seat is left

## Scope
`web`: the label is rendered client-side from `availableSeats`. `e2e-tests`: one new UI test that proves it in the browser (added in revision 2, so AC-3 no longer depends on a manual look). No production code in `e2e-tests`, no contract change.

## Steps
1. web: add `src/seats.test.ts` (node:test) with the AC-1 and AC-2 cases, plus `tsconfig.test.json`, and extend `npm test` to `tsc -p tsconfig.test.json && node --test <compiled seats test>` before the existing server test. Node is v20 (no native TS stripping), so the test is compiled. Run it and see it fail. *(Built.)*
2. web: add `src/seats.ts` exporting `formatSeatsLeft(n)`: `"1 seat left"` when n is 1, else `"N seats left"`. No DOM or React dependency. The test now passes. *(Built.)*
3. web: use it in `BookPage.tsx:63`; EventCard stays as it is. Also, to keep the SPA build green, `tsconfig.json` excludes `src/**/*.test.ts` and `.gitignore` ignores `dist-test/`. *(Built.)*
4. e2e-tests: add one test to `tests/ui.spec.ts` (the file `verify-e2e` runs via `npm run test:ui`): "book page says '1 seat left' when one seat remains".
   - Pick the last event from `GET /api/events` with 1 to 9 seats left (the seed has several; last, so it does not collide with the first-card bookings of the other UI tests).
   - If it has more than one seat, book `availableSeats - 1` through the gateway API (`POST /api/bookings`, `uniqueEmail("ui-seat")`; at most 8, within the 1..10 limit). If it already has exactly one (a rerun on the same stack), book nothing.
   - Assert through the API that it now has exactly 1 seat left, so a failure points at the setup and not the page.
   - Open `/#/book/<id>`, expect the text "1 seat left" visible and "1 seats left" absent.
   - `npm run typecheck` in e2e-tests must stay clean.
5. Show it fails before the fix: temporarily revert only the `BookPage.tsx` label to the old `{event.availableSeats} seats left` in the web worktree, run the stack and the new test (expect a failure on the label), restore the fix, and run again (expect a pass). One extra stack build; the fix is restored before verify.

## Proof
- Test commands (from `hub/polyrepo.json`): web `npm test`; e2e-tests `npm test`.
- AC-1 and AC-2: `web/src/seats.test.ts`, failing before the fix.
- AC-3: the new test in `e2e-tests/tests/ui.spec.ts`, red before the fix (step 5), green after, and part of the required `verify-e2e` check (`npm run test:ui`). `npm run build:spa` type-checks BookPage.
- `e2e-tests`' own test command, `npm test`, runs Playwright and needs the stack running. I will bring the stack up for that run and take it down afterwards, as with `verify-e2e`. The command is not changed.

## Risks and rollback
- Low: text-only change in web; the `npm test` script change is the only build-side risk. Rollback is a revert of each repo's branch.
- The new test consumes seats on a seeded scarce event and does not give them back (the hub already notes that bookings are not cleaned up). It only drains that one event to 1 seat and is rerun-safe. The existing 409 test still passes, since it asks for more than the seats left on the first scarce event.
- It relies on the seed having an event with 1 to 9 seats left, as `api.spec.ts` already does.
- A fresh stack is the cleanest baseline; the seed resets on a new stack.

## Open questions
- [x] Same fix for EventCard? No: the card stays as it is (user, this session). Step 3 covers BookPage only.
- [x] How is AC-3 proved when the user cannot check by hand? A UI e2e test that books an event down to one seat (user, this session).

## Deviations
Revision 2 (after build, before close): the user cannot look at the page by hand, so AC-3 changes from a manual check to a UI e2e test. This adds `e2e-tests` to the scope (step 4) and a red-before-fix run (step 5). Steps 1 to 3 are already built in the web worktree and unchanged; `tsconfig.json` and `.gitignore` in web are listed in step 3 now, where they were an unrecorded addition.
