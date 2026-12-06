# Intent — The book page says "1 seats left" when one seat is left

## Problem
Customers on the book page (`web/src/pages/BookPage.tsx:63`) see "1 seats left" when exactly one seat remains. The event card (`EventCard.tsx:13`) has the same wording ("1 of N seats left").

## Outcome
With one seat left the book page reads "1 seat left"; other counts read "N seats left" as before.

## Repo
`web` only. No route, event, queue or data contract changes (the `availableSeats` field is unchanged).

## Non-goals
Reworded copy beyond singular/plural.

## Open questions
- [x] Should the event card ("1 of N seats left") get the same fix? No: out of scope, the card stays as it is.
