import assert from "node:assert/strict";
import { test } from "node:test";
import { handle } from "../src/consumer.js";
import { parseBookingCreated, pointsFor } from "../src/points.js";

const event = { bookingId: "b1", eventId: "e1", email: " Ada@Example.com ", quantity: 3, bookedAt: "2026-12-01T10:00:00.000Z" };
const memoryStore = () => {
  const rows = new Map();
  return { rows, async award(b, amount) { if (rows.has(b.bookingId)) return false; rows.set(b.bookingId, { email: b.email, points: amount }); return true; } };
};
const quiet = { info() {}, warn() {}, error() {} };

test("a booking earns 10 points per seat, for a normalised email", () => {
  const b = parseBookingCreated(Buffer.from(JSON.stringify(event)));
  assert.equal(b.email, "ada@example.com");
  assert.equal(pointsFor(b), 30);
});

test("a message without the fields or with a bad quantity is rejected", async () => {
  const store = memoryStore();
  assert.equal(await handle(Buffer.from("not json"), store, quiet), "reject");
  assert.equal(await handle(Buffer.from(JSON.stringify({ ...event, quantity: 0 })), store, quiet), "reject");
  assert.equal(await handle(Buffer.from(JSON.stringify({ ...event, email: "" })), store, quiet), "reject");
});

test("a redelivered booking earns its points once", async () => {
  const store = memoryStore();
  const body = Buffer.from(JSON.stringify(event));
  assert.equal(await handle(body, store, quiet), "ack");
  assert.equal(await handle(body, store, quiet), "ack");
  assert.deepEqual([...store.rows.values()], [{ email: "ada@example.com", points: 30 }]);
});
