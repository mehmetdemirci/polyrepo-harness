# Spec — The book page says "1 seats left" when one seat is left

## Acceptance criteria
- AC-1: `formatSeatsLeft(1)` returns "1 seat left"; the test fails before the fix (helper absent). Proof: new unit test in web (`npm test`).
- AC-2: `formatSeatsLeft(0)`, `(2)` and `(10)` return "0 seats left", "2 seats left" and "10 seats left". Proof: same unit test.
- AC-3: On the book page of an event with exactly one seat left, the label reads "1 seat left" and never "1 seats left". Proof: a new UI test in `e2e-tests/tests/ui.spec.ts` that books an event down to one seat and reads the label on `#/book/<id>`; it fails before the fix and passes after, and runs in the required `verify-e2e` check (`npm run test:ui`). Supporting: BookPage uses `formatSeatsLeft(event.availableSeats)`, type-checked by `npm run build:spa`.

## Behaviour
- Given an event with 1 available seat, when the book page loads, then it shows "1 seat left" (AC-1, AC-3).
- Given an event with several seats left, when someone books all but one through the API and opens its book page, then it shows "1 seat left" (AC-3).

## Contracts
None touched.
