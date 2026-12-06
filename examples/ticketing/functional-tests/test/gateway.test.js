import assert from "node:assert/strict";
import { test } from "node:test";
import { api } from "../lib/gateway.js";

const ORIGIN = "https://shop.example.com";

test("only published routes exist: unknown and backend-only paths are 404", async () => {
  for (const path of ["/api/unknown", "/events", "/bookings?email=a@example.com", "/notifications?email=a@example.com", "/healthz"]) {
    const res = await api(path);
    await res.arrayBuffer();
    assert.equal(res.status, 404, path);
  }
});

test("a published route answers other methods with 405 and the allowed ones", async () => {
  const cases = [
    ["DELETE", "/api/bookings", "GET, POST"],
    ["PUT", "/api/events/evt-harbor-lights", "GET"],
    ["POST", "/api/events", "GET"],
    ["POST", "/api/notifications", "GET"],
  ];
  for (const [method, path, allow] of cases) {
    const res = await api(path, { method });
    await res.arrayBuffer();
    assert.equal(res.status, 405, `${method} ${path}`);
    assert.equal(res.headers.get("allow"), allow, `${method} ${path}`);
  }
});

test("a CORS preflight allows any origin to POST a booking with the listed headers", async () => {
  const res = await api("/api/bookings", {
    method: "OPTIONS",
    headers: {
      Origin: ORIGIN,
      "Access-Control-Request-Method": "POST",
      "Access-Control-Request-Headers": "content-type, x-request-id",
    },
  });
  assert.equal(res.status, 204);
  assert.equal(res.headers.get("access-control-allow-origin"), "*");
  assert.equal(res.headers.get("access-control-allow-methods"), "POST");
  assert.equal(res.headers.get("access-control-allow-headers"), "content-type, x-request-id");
  assert.equal(res.headers.get("access-control-max-age"), String(12 * 60 * 60));
});

test("a CORS preflight for a method or header outside the list is not allowed", async () => {
  const preflights = [
    { "Access-Control-Request-Method": "DELETE" },
    { "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "authorization" },
  ];
  for (const headers of preflights) {
    const res = await api("/api/bookings", { method: "OPTIONS", headers: { Origin: ORIGIN, ...headers } });
    await res.arrayBuffer();
    assert.equal(res.headers.get("access-control-allow-origin"), null, JSON.stringify(headers));
    assert.equal(res.headers.get("access-control-allow-methods"), null, JSON.stringify(headers));
  }
});

test("a cross-origin read is allowed and can see X-Request-Id", async () => {
  const res = await api("/api/events", { headers: { Origin: ORIGIN } });
  await res.arrayBuffer();
  assert.equal(res.status, 200);
  assert.equal(res.headers.get("access-control-allow-origin"), "*");
  assert.match(res.headers.get("access-control-expose-headers") ?? "", /x-request-id/i);
});

test("X-Request-Id reaches booking-api and comes back; without one, booking-api makes one up", async () => {
  const sent = `fn-${Date.now()}`;
  const echoed = await api("/api/events", { headers: { "X-Request-Id": sent } });
  await echoed.arrayBuffer();
  assert.equal(echoed.headers.get("x-request-id"), sent);

  const generated = await api("/api/events");
  await generated.arrayBuffer();
  assert.match(generated.headers.get("x-request-id") ?? "", /^\S{8,}$/);
});

test("only POST /api/bookings is rate limited: a burst of 30 reads is never 429", async () => {
  const paths = ["/api/events", "/api/events/evt-harbor-lights", "/api/bookings?email=burst@example.com"];
  const responses = await Promise.all(Array.from({ length: 30 }, (_, i) => api(paths[i % paths.length])));
  await Promise.all(responses.map((r) => r.arrayBuffer()));
  assert.deepEqual([...new Set(responses.map((r) => r.status))], [200]);
});

test("the gateway's health endpoint answers ok", async () => {
  const res = await api("/__health");
  assert.equal(res.status, 200);
  assert.equal((await res.json()).status, "ok");
});
