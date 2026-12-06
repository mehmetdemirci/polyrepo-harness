// Everything goes through the api-gateway, as a client would: no database access, no internal ports.
import assert from "node:assert/strict";

export const API_URL = (process.env.API_URL ?? "http://localhost:8000").replace(/\/+$/, "");

// The gateway allows 10 POST /api/bookings per second per client IP (burst 10): a full bucket after this long.
export const RATE_LIMIT_REFILL_MS = 1_100;

export const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

export function api(path, init = {}) {
  return fetch(`${API_URL}${path}`, { signal: AbortSignal.timeout(10_000), ...init });
}

export async function getJson(path) {
  const res = await api(path);
  const text = await res.text();
  assert.equal(res.status, 200, `GET ${path}: ${res.status} ${text}`);
  return JSON.parse(text);
}

export const listEvents = () => getJson("/api/events");
export const getEvent = (id) => getJson(`/api/events/${encodeURIComponent(id)}`);
export const bookingsOf = (email) => getJson(`/api/bookings?email=${encodeURIComponent(email)}`);
export const notificationsOf = (email) => getJson(`/api/notifications?email=${encodeURIComponent(email)}`);

export function uniqueEmail(prefix) {
  return `fn-${prefix}-${Date.now()}-${Math.floor(Math.random() * 1e6)}@example.com`;
}

/** The events with the most free seats: bookings made only to test a rule take seats from these. */
export function roomiest(events, count = 1) {
  return [...events].sort((a, b) => b.availableSeats - a.availableSeats).slice(0, count);
}

/**
 * POST /api/bookings. A 429 from the gateway's rate limiter is waited out and retried, so a rule test
 * never fails because this suite, or a suite that ran just before it, used up the per-IP bucket.
 * Pass `raw` to send a body that is not JSON-encoded.
 */
export async function postBooking(body, { contentType = "application/json", raw } = {}) {
  for (let attempt = 1; ; attempt++) {
    const res = await api("/api/bookings", {
      method: "POST",
      headers: { "Content-Type": contentType },
      body: raw ?? JSON.stringify(body),
    });
    if (res.status !== 429 || attempt === 40) return res;
    await res.arrayBuffer();
    await sleep(250);
  }
}

/** Books and expects 201; returns the booking. */
export async function book(eventId, email, quantity = 1) {
  const res = await postBooking({ eventId, email, quantity });
  const text = await res.text();
  assert.equal(res.status, 201, `POST /api/bookings ${eventId} x${quantity}: ${res.status} ${text}`);
  return JSON.parse(text);
}

/** Asserts an RFC 7807 problem details response and returns its body. */
export async function expectProblem(res, status, title) {
  const text = await res.text();
  assert.equal(res.status, status, text);
  assert.match(res.headers.get("content-type") ?? "", /^application\/problem\+json/);
  const problem = JSON.parse(text);
  assert.equal(problem.status, status);
  assert.equal(problem.title, title);
  return problem;
}

/** Calls `probe` until it returns a truthy value, which it returns; fails after `timeout` ms. */
export async function poll(probe, { timeout = 20_000, interval = 500, what = "condition" } = {}) {
  const deadline = Date.now() + timeout;
  for (;;) {
    const value = await probe();
    if (value) return value;
    if (Date.now() > deadline) assert.fail(`timed out after ${timeout} ms waiting for ${what}`);
    await sleep(interval);
  }
}
