---
repos: web
---
# Plan — The book page says "1 seats left" when one seat is left

## Scope
`web` only: the label is rendered client-side from `availableSeats`.

## Steps
1. web: add `src/seats.test.ts` (node:test) with the AC-1 and AC-2 cases, plus `tsconfig.test.json`, and extend `npm test` to `tsc -p tsconfig.test.json && node --test <compiled seats test>` before the existing server test. Node is v20 (no native TS stripping), so the test is compiled. Run it and see it fail.
2. web: add `src/seats.ts` exporting `formatSeatsLeft(n)`: `"1 seat left"` when n is 1, else `"N seats left"`. No DOM or React dependency. The test now passes.
3. web: use it in `BookPage.tsx:63`; EventCard too if the open question is answered yes.

## Proof
Test command for web: `npm test` (from `hub/polyrepo.json`). AC-1 and AC-2: `seats.test.ts`, failing before the fix. AC-3: `npm run build:spa` type-checks, plus a manual look at an event with one seat.

## Risks and rollback
Low: a text-only change; rollback is a revert. The `npm test` script change is the only build-side risk.

## Open questions
- [x] Same fix for EventCard? No: the card stays as it is (user, this session). Step 3 covers BookPage only.

## Deviations
