import assert from "node:assert/strict";
import { test } from "node:test";
import { createStore } from "../src/store.js";

// A minimal stand-in for a Mongo collection: find().sort().limit().toArray() over in-memory documents.
function fakeCollection(docs, seen) {
  return {
    find(filter) {
      seen.filter = filter;
      let out = docs.filter((d) => d.email === filter.email);
      const cursor = {
        sort(spec) {
          seen.sort = spec;
          out = [...out].sort((a, b) => (b.awardedAt - a.awardedAt) || String(a._id).localeCompare(String(b._id)));
          return cursor;
        },
        limit(n) { seen.limit = n; out = out.slice(0, n); return cursor; },
        async toArray() { return out; },
      };
      return cursor;
    },
  };
}

test("history sorts newest first, limits, and maps _id to bookingId (AC-1, AC-2)", async () => {
  const seen = {};
  const docs = [
    { _id: "b1", email: "a@b.c", eventId: "e1", points: 10, awardedAt: new Date("2026-12-01T09:00:00Z") },
    { _id: "b2", email: "a@b.c", eventId: "e2", points: 20, awardedAt: new Date("2026-12-02T10:00:00Z") },
    { _id: "x", email: "other@b.c", eventId: "e2", points: 5, awardedAt: new Date("2026-12-03T10:00:00Z") },
  ];
  const store = createStore(fakeCollection(docs, seen));
  const rows = await store.history("a@b.c", 100);
  assert.deepEqual(seen.filter, { email: "a@b.c" });
  assert.deepEqual(seen.sort, { awardedAt: -1, _id: 1 });
  assert.equal(seen.limit, 100);
  assert.deepEqual(rows.map((r) => r.bookingId), ["b2", "b1"]);
  assert.deepEqual(Object.keys(rows[0]).sort(), ["awardedAt", "bookingId", "eventId", "points"]);
});
