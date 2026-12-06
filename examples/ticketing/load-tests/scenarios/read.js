// Mostly-read load, as browsing customers make it: the events list, an event's details, and a customer's
// bookings and notifications. setup() makes one booking (one seat on the roomiest event) so the customer's
// lists are not empty; everything else reads.
import exec from "k6/execution";
import http from "k6/http";
import { check, sleep } from "k6";

const BASE_URL = (__ENV.BASE_URL || "http://localhost:8000").replace(/\/+$/, "");
const NAMES = ["GET /api/events", "GET /api/events/{id}", "GET /api/bookings?email=", "GET /api/notifications?email="];

export const options = {
  scenarios: {
    browse: {
      executor: "ramping-arrival-rate", // iterations per second, 4 requests each
      startRate: 5,
      timeUnit: "1s",
      preAllocatedVUs: 20,
      maxVUs: 50,
      stages: [
        { duration: "10s", target: 20 },
        { duration: "30s", target: 20 },
        { duration: "5s", target: 0 },
      ],
    },
  },
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(95)<500", "p(99)<1500"],
    checks: ["rate>0.99"],
    ...Object.fromEntries(NAMES.map((name) => [`http_req_duration{name:${name}}`, ["p(95)<500"]])),
  },
};

export function setup() {
  const res = http.get(`${BASE_URL}/api/events`);
  if (res.status !== 200) exec.test.abort(`GET ${BASE_URL}/api/events: ${res.status}; is the stack up?`);
  const events = res.json();
  const roomiest = events.reduce((a, b) => (b.availableSeats > a.availableSeats ? b : a));
  const email = `load-reader-${Date.now()}@example.com`;
  const body = JSON.stringify({ eventId: roomiest.id, email, quantity: 1 });
  for (let attempt = 1; attempt <= 20; attempt++) { // 429: the per-IP bucket refills within a second
    const booked = http.post(`${BASE_URL}/api/bookings`, body, {
      headers: { "Content-Type": "application/json" },
      responseCallback: http.expectedStatuses(201, 429),
    });
    if (booked.status === 201) return { ids: events.map((e) => e.id), email };
    if (booked.status !== 429) exec.test.abort(`POST /api/bookings: ${booked.status} ${booked.body}`);
    sleep(0.25);
  }
  exec.test.abort("POST /api/bookings stayed rate limited");
}

export default function ({ ids, email }) {
  const q = encodeURIComponent(email);
  const id = ids[Math.floor(Math.random() * ids.length)];

  const list = http.get(`${BASE_URL}/api/events`, { tags: { name: NAMES[0] } });
  check(list, { "events: 200 with events": (r) => r.status === 200 && r.json().length === ids.length });

  const detail = http.get(`${BASE_URL}/api/events/${encodeURIComponent(id)}`, { tags: { name: NAMES[1] } });
  check(detail, { "event: 200 with that id": (r) => r.status === 200 && r.json().id === id });

  const bookings = http.get(`${BASE_URL}/api/bookings?email=${q}`, { tags: { name: NAMES[2] } });
  check(bookings, { "bookings: 200 with the customer's booking": (r) => r.status === 200 && r.json().length === 1 });

  // The notification is created asynchronously, so it may not be there in the first second.
  const notifications = http.get(`${BASE_URL}/api/notifications?email=${q}`, { tags: { name: NAMES[3] } });
  check(notifications, { "notifications: 200": (r) => r.status === 200 && Array.isArray(r.json()) });
}
