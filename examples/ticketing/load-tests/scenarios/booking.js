// Bounded booking load: 5 bookings of one seat per second for 30 s (at most 150 seats), half the gateway's
// limit of 10 POST /api/bookings per second per client IP. A 429 is not an error here: it is counted apart
// (booking_rate_limited) and must stay rare. Only events with at least 1000 free seats are booked, so the
// nearly sold-out events and the seats e2e-tests and functional-tests rely on stay as they are.
import exec from "k6/execution";
import http from "k6/http";
import { check } from "k6";
import { Rate } from "k6/metrics";

const BASE_URL = (__ENV.BASE_URL || "http://localhost:8000").replace(/\/+$/, "");
const RATE = 5; // bookings per second
const DURATION_S = 30;
const MAX_BOOKINGS = RATE * DURATION_S; // the executor may start one more iteration at the end: capped below
const MIN_FREE_SEATS = 1000;

const confirmed = new Rate("booking_confirmed");
const rateLimited = new Rate("booking_rate_limited");

export const options = {
  scenarios: {
    book: {
      executor: "constant-arrival-rate",
      rate: RATE,
      timeUnit: "1s",
      duration: `${DURATION_S}s`,
      preAllocatedVUs: 5,
      maxVUs: 10,
    },
  },
  thresholds: {
    http_req_failed: ["rate<0.01"],
    "http_req_duration{name:POST /api/bookings}": ["p(95)<800", "p(99)<2000"],
    booking_confirmed: ["rate>0.95"],
    booking_rate_limited: ["rate<0.05"],
    checks: ["rate>0.99"],
    "checks{budget:seats}": ["rate==1"],
  },
};

function events() {
  const res = http.get(`${BASE_URL}/api/events`);
  if (res.status !== 200) exec.test.abort(`GET ${BASE_URL}/api/events: ${res.status}; is the stack up?`);
  return res.json();
}

export function setup() {
  const targets = events().filter((e) => e.availableSeats >= MIN_FREE_SEATS);
  if (targets.length === 0) {
    exec.test.abort(`no event has ${MIN_FREE_SEATS}+ free seats; restart the stack with docker compose down -v`);
  }
  return { targets: targets.map(({ id, availableSeats }) => ({ id, availableSeats })), runId: Date.now() };
}

export default function ({ targets, runId }) {
  const n = exec.scenario.iterationInTest;
  if (n >= MAX_BOOKINGS) return;
  const event = targets[n % targets.length];
  const email = `load-booker-${runId}-${n}@example.com`;
  const res = http.post(`${BASE_URL}/api/bookings`, JSON.stringify({ eventId: event.id, email, quantity: 1 }), {
    headers: { "Content-Type": "application/json" },
    tags: { name: "POST /api/bookings" },
    responseCallback: http.expectedStatuses(201, 429),
  });
  rateLimited.add(res.status === 429);
  if (res.status === 429) return;
  confirmed.add(res.status === 201);
  check(res, {
    "booking: 201 confirmed for that event": (r) =>
      r.status === 201 && r.json().status === "confirmed" && r.json().eventId === event.id,
  });
}

export function teardown({ targets }) {
  const now = new Map(events().map((e) => [e.id, e.availableSeats]));
  const taken = targets.reduce((sum, t) => sum + (t.availableSeats - now.get(t.id)), 0);
  check(taken, { [`seats taken stay within the budget of ${MAX_BOOKINGS}`]: (s) => s >= 0 && s <= MAX_BOOKINGS },
    { budget: "seats" });
}
