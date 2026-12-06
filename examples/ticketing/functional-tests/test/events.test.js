import assert from "node:assert/strict";
import { test } from "node:test";
import { api, expectProblem, getEvent, listEvents } from "../lib/gateway.js";

test("events are listed by start time and never have more free seats than capacity, or fewer than zero", async () => {
  const events = await listEvents();
  assert.ok(events.length > 0);
  assert.equal(new Set(events.map((e) => e.id)).size, events.length, "event ids are unique");

  const starts = events.map((e) => Date.parse(e.startsAt));
  assert.ok(starts.every(Number.isFinite), "every startsAt is a date");
  assert.deepEqual(starts, [...starts].sort((a, b) => a - b));

  for (const e of events) {
    assert.ok(Number.isInteger(e.availableSeats) && e.availableSeats >= 0, `${e.id}: ${e.availableSeats} seats`);
    assert.ok(e.availableSeats <= e.capacity, `${e.id}: ${e.availableSeats} of ${e.capacity} seats`);
  }
});

test("an event's details match its entry in the list", async () => {
  const events = await listEvents();
  for (const listed of [events[0], events.at(-1)]) {
    const { availableSeats, ...details } = await getEvent(listed.id);
    const { availableSeats: _, ...expected } = listed;
    assert.deepEqual(details, expected);
    assert.ok(Number.isInteger(availableSeats));
  }
});

test("an unknown event is a 404 problem naming the id", async () => {
  const problem = await expectProblem(await api("/api/events/evt-does-not-exist"), 404, "Event not found");
  assert.match(problem.detail, /evt-does-not-exist/);
});
