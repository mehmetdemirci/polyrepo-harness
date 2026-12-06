import assert from "node:assert/strict";
import { before, describe, test } from "node:test";
import { api, book, expectProblem, listEvents, notificationsOf, poll, roomiest, sleep, uniqueEmail } from "../lib/gateway.js";
import { murmur3, replicaOf } from "../lib/partition.js";

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;

test("the replica helper hashes like booking-api (its Murmur3 reference vectors)", () => {
  const utf8 = (s) => new TextEncoder().encode(s);
  assert.equal(murmur3(utf8("hello")), 0x248bfa47);
  assert.equal(murmur3(utf8("Hello, world!"), 1234), 0xfaf6cdb3);
  assert.equal(murmur3(Uint8Array.of(0x21, 0x43, 0x65)), 0x7e4a8634);
});

describe("booking.created notifications", () => {
  const email = uniqueEmail("notify");
  const bookings = [];

  before(async () => {
    // One booking per event-publisher replica: each relays only its own partitions.
    const events = await listEvents();
    for (const replica of [0, 1]) {
      const [event] = roomiest(events.filter((e) => replicaOf(e.id) === replica));
      assert.ok(event, `an event relayed by event-publisher-${replica}`);
      bookings.push(await book(event.id, email, replica + 1));
    }
    await poll(
      async () => {
        const list = await notificationsOf(email);
        return bookings.every((b) => list.some((n) => n.bookingId === b.id));
      },
      { timeout: 20_000, what: `notifications for ${email}` },
    );
  });

  test("each booking yields exactly one notification, whichever publisher replica relays it", async () => {
    await sleep(2_000); // a second relay or a redelivery would have been stored by now
    const list = await notificationsOf(email);
    assert.equal(list.length, bookings.length, JSON.stringify(list));
    for (const b of bookings) {
      const [n, ...duplicates] = list.filter((x) => x.bookingId === b.id);
      assert.deepEqual(duplicates, [], `one notification for booking ${b.id}`);
      assert.equal(n.email, email);
      assert.equal(n.message, `Your booking ${b.id} for ${b.quantity} ticket(s) to ${b.eventId} is confirmed.`);
      // eventId here is the message id (the idempotency key), not the concert id
      assert.match(n.eventId, UUID);
      assert.ok(Number.isFinite(Date.parse(n.createdAt)));
    }
    assert.notEqual(list[0].eventId, list[1].eventId);
  });

  test("notifications are found by email, trimmed and case-insensitive, and by no other email", async () => {
    const ids = (list) => list.map((n) => n.bookingId).sort();
    const expected = bookings.map((b) => b.id).sort();
    assert.deepEqual(ids(await notificationsOf(` ${email.toUpperCase()} `)), expected);
    assert.deepEqual(await notificationsOf(uniqueEmail("nobody")), []);
  });
});

test("notifications need a non-blank email", async () => {
  for (const query of ["?email=", "?email=%20"]) {
    await expectProblem(await api(`/api/notifications${query}`), 400, "email query parameter is required");
  }
});
