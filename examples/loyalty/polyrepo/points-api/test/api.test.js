import assert from "node:assert/strict";
import { test } from "node:test";
import { createApp } from "../src/http.js";

test("GET /points/{email} returns the balance of a normalised email", async (t) => {
  const seen = [];
  const store = { async balance(email) { seen.push(email); return email === "ada@example.com" ? 30 : 0; } };
  const server = createApp(store).listen(0);
  t.after(() => server.close());
  await new Promise((r) => server.once("listening", r));
  const base = `http://127.0.0.1:${server.address().port}`;
  assert.deepEqual(await (await fetch(`${base}/points/ADA%40example.com`)).json(), { email: "ada@example.com", points: 30 });
  assert.equal((await fetch(`${base}/points/nobody`)).status, 400);
  assert.equal((await fetch(`${base}/points/%E0%A4%A`)).status, 400); // a malformed escape, not a crash
  assert.equal((await fetch(`${base}/other`)).status, 404);
  assert.equal((await fetch(`${base}/healthz`)).status, 200);
  assert.deepEqual(seen, ["ada@example.com"]);
});

test("a store that is down gives 503", async (t) => {
  const server = createApp({ async balance() { throw new Error("down"); } }).listen(0);
  t.after(() => server.close());
  await new Promise((r) => server.once("listening", r));
  assert.equal((await fetch(`http://127.0.0.1:${server.address().port}/points/a@b.c`)).status, 503);
});

// --- GET /points/{email}/history ---

const rows = [
  { bookingId: "b2", eventId: "e1", points: 20, awardedAt: new Date("2026-12-02T10:00:00Z") },
  { bookingId: "b1", eventId: "e1", points: 10, awardedAt: new Date("2026-12-01T09:00:00Z") },
];

async function start(t, store) {
  const server = createApp(store).listen(0);
  t.after(() => server.close());
  await new Promise((r) => server.once("listening", r));
  return `http://127.0.0.1:${server.address().port}`;
}

function historyStore(data, calls = []) {
  return {
    async balance() { return data.reduce((s, r) => s + r.points, 0); },
    async history(email, limit) { calls.push([email, limit]); return data.slice(0, limit); },
  };
}

test("history: one entry per booking with ISO awardedAt, in the order the store gives (AC-1, AC-2)", async (t) => {
  const base = await start(t, historyStore(rows));
  const res = await fetch(`${base}/points/ada@example.com/history`);
  assert.equal(res.status, 200);
  assert.deepEqual(await res.json(), {
    email: "ada@example.com",
    history: [
      { bookingId: "b2", eventId: "e1", points: 20, awardedAt: "2026-12-02T10:00:00.000Z" },
      { bookingId: "b1", eventId: "e1", points: 10, awardedAt: "2026-12-01T09:00:00.000Z" },
    ],
  });
});

test("history: email is normalised; bad input is 400; down store is 503; unknown member is empty (AC-3)", async (t) => {
  const calls = [];
  const base = await start(t, historyStore([], calls));
  assert.deepEqual(await (await fetch(`${base}/points/ADA%40Example.com/history`)).json(), { email: "ada@example.com", history: [] });
  assert.equal(calls[0][0], "ada@example.com");
  assert.equal((await fetch(`${base}/points/nobody/history`)).status, 400);
  assert.equal((await fetch(`${base}/points/%E0%A4%A/history`)).status, 400);
  const down = await start(t, { async history() { throw new Error("down"); } });
  assert.equal((await fetch(`${down}/points/a@b.c/history`)).status, 503);
});

test("history: ?limit= defaults to 100, caps at 500, rejects invalid values (AC-4)", async (t) => {
  const calls = [];
  const base = await start(t, historyStore(rows, calls));
  await fetch(`${base}/points/a@b.c/history`);
  await fetch(`${base}/points/a@b.c/history?limit=1`);
  await fetch(`${base}/points/a@b.c/history?limit=500`);
  assert.deepEqual(calls.map((c) => c[1]), [100, 1, 500]);
  const body = await (await fetch(`${base}/points/a@b.c/history?limit=1`)).json();
  assert.equal(body.history.length, 1);
  for (const bad of ["0", "-1", "abc", "1.5", "501"]) {
    assert.equal((await fetch(`${base}/points/a@b.c/history?limit=${bad}`)).status, 400, `limit=${bad}`);
  }
  assert.equal(calls.length, 4); // rejected requests never reach the store
});

test("history: an empty ?limit= (a blank form field) is treated as absent: default 100 (bug-001 AC-1)", async (t) => {
  const calls = [];
  const base = await start(t, historyStore(rows, calls));
  const res = await fetch(`${base}/points/a@b.c/history?limit=`);
  assert.equal(res.status, 200);
  assert.deepEqual(calls.map((c) => c[1]), [100]);
});

test("history: no booking twice, and the points add up to the balance (AC-5)", async (t) => {
  const base = await start(t, historyStore(rows));
  const { history } = await (await fetch(`${base}/points/a@b.c/history`)).json();
  const { points } = await (await fetch(`${base}/points/a@b.c`)).json();
  assert.equal(new Set(history.map((h) => h.bookingId)).size, history.length);
  assert.equal(history.reduce((s, h) => s + h.points, 0), points);
});
