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
