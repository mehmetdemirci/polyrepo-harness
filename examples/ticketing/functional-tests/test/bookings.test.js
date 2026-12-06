import assert from "node:assert/strict";
import { test } from "node:test";
import {
  RATE_LIMIT_REFILL_MS, api, book, bookingsOf, expectProblem, getEvent, listEvents, postBooking, roomiest, sleep,
  uniqueEmail,
} from "../lib/gateway.js";

test("concurrent bookings for an event's last seats never oversell it", async (t) => {
  // The nearly sold-out event with the fewest seats left (the seed has several); it ends sold out, which
  // e2e-tests' overbooking test still accepts (it books one seat more than are left).
  const events = await listEvents();
  const scarce = events
    .map((e, i) => ({ ...e, i }))
    .filter((e) => e.availableSeats >= 1 && e.availableSeats <= 6)
    .sort((a, b) => a.availableSeats - b.availableSeats || b.i - a.i)[0];
  if (!scarce) return t.skip("no event with 1-6 seats left: restart the stack with `docker compose down -v`");

  const seats = scarce.availableSeats;
  const attempts = seats + 4; // at most 10: one burst that fits the per-IP rate limit
  await sleep(RATE_LIMIT_REFILL_MS);
  const responses = await Promise.all(
    Array.from({ length: attempts }, (_, i) =>
      postBooking({ eventId: scarce.id, email: uniqueEmail(`race${i}`), quantity: 1 })),
  );

  const confirmed = responses.filter((r) => r.status === 201);
  const rejected = responses.filter((r) => r.status !== 201);
  assert.equal(confirmed.length, seats, `statuses: ${responses.map((r) => r.status)}`);
  for (const res of rejected) await expectProblem(res, 409, "Not enough seats");
  for (const res of confirmed) assert.equal((await res.json()).status, "confirmed");
  assert.equal((await getEvent(scarce.id)).availableSeats, 0);
  await sleep(RATE_LIMIT_REFILL_MS); // leave a full rate-limit bucket for whatever runs next
});

test("a customer's bookings list holds only their bookings, newest first", async () => {
  const [event] = roomiest(await listEvents());
  const alice = uniqueEmail("alice");
  const bob = uniqueEmail("bob");

  const first = await book(event.id, alice);
  const bobs = await book(event.id, bob);
  const second = await book(event.id, alice);

  const list = await bookingsOf(alice);
  assert.deepEqual(list.map((b) => b.id), [second.id, first.id]);
  assert.ok(list.every((b) => b.email === alice && b.status === "confirmed"));
  assert.deepEqual((await bookingsOf(bob)).map((b) => b.id), [bobs.id]);
  assert.deepEqual(await bookingsOf(uniqueEmail("nobody")), []);
});

test("emails are trimmed and case-insensitive, for booking and for lookup", async () => {
  const [event] = roomiest(await listEvents());
  const email = uniqueEmail("case");

  const booking = await book(event.id, `  ${email.toUpperCase()} `);
  assert.equal(booking.email, email);
  const mixed = email.replace(/^fn/, "FN").replace("example.com", "Example.COM");
  assert.deepEqual((await bookingsOf(mixed)).map((b) => b.id), [booking.id]);
});

test("a booking takes 1 to 10 tickets and reserves exactly that many seats", async () => {
  const [event] = roomiest(await listEvents());
  for (const quantity of [1, 10]) {
    const before = (await getEvent(event.id)).availableSeats;
    const booking = await book(event.id, uniqueEmail(`qty${quantity}`), quantity);
    assert.equal(booking.quantity, quantity);
    assert.ok(booking.id && Number.isFinite(Date.parse(booking.bookedAt)), JSON.stringify(booking));
    assert.equal((await getEvent(event.id)).availableSeats, before - quantity);
  }
});

test("booking an unknown event is a 404 problem and stores nothing", async () => {
  const email = uniqueEmail("unknown");
  const res = await postBooking({ eventId: "evt-does-not-exist", email, quantity: 1 });
  const problem = await expectProblem(res, 404, "Event not found");
  assert.match(problem.detail, /evt-does-not-exist/);
  assert.deepEqual(await bookingsOf(email), []);
});

test("invalid bookings are 400 validation problems naming the one failing field, checked before the event", async () => {
  const [event] = await listEvents();
  const email = uniqueEmail("invalid");
  const cases = [
    [{ email, quantity: 1 }, "eventId", "is required"],
    [{ eventId: "   ", email, quantity: 1 }, "eventId", "is required"],
    [{ eventId: event.id, quantity: 1 }, "email", "is required"],
    [{ eventId: event.id, email: "someone@localhost", quantity: 1 }, "email", "is not a valid email address"],
    // validation comes before the event lookup: an unknown event with a bad quantity is a 400, not a 404
    [{ eventId: "evt-does-not-exist", email, quantity: 0 }, "quantity", "must be between 1 and 10"],
  ];
  for (const [body, field, reason] of cases) {
    const problem = await expectProblem(await postBooking(body), 400, "Validation failed");
    assert.deepEqual(problem.errors, { [field]: [reason] }, JSON.stringify(body));
  }
  assert.deepEqual(await bookingsOf(email), []);
});

test("a booking must be sent as JSON", async () => {
  const [event] = await listEvents();
  const body = JSON.stringify({ eventId: event.id, email: uniqueEmail("json"), quantity: 1 });

  assert.equal((await postBooking(null, { raw: '{"eventId":' })).status, 400, "malformed JSON");
  assert.equal((await postBooking(null, { raw: "" })).status, 400, "empty body");
  assert.equal((await postBooking(null, { raw: body, contentType: "text/plain" })).status, 415, "not JSON");
});

test("listing bookings requires an email", async () => {
  for (const query of ["", "?email=", "?email=%20%20"]) {
    const problem = await expectProblem(await api(`/api/bookings${query}`), 400, "Validation failed");
    assert.deepEqual(problem.errors, { email: ["is required"] }, query);
  }
});
