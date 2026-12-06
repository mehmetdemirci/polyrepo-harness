import { expect, test } from "@playwright/test";
import { apiContext, listEvents, sleep, uniqueEmail } from "./helpers";

// KrakenD limits POST /api/bookings to 10 requests/second per client IP (burst 10) (qos/ratelimit/router).
// The burst uses an invalid quantity so no seats are consumed: the limiter runs before the backend,
// so non-limited requests get 400 from booking-api and limited ones get 429 from KrakenD.
test("POST /api/bookings is rate limited (429)", async () => {
  const api = await apiContext();
  try {
    const [event] = await listEvents(api);
    const burst = await Promise.all(
      Array.from({ length: 30 }, () =>
        api.post("/api/bookings", { data: { eventId: event.id, email: uniqueEmail("burst"), quantity: 0 } }),
      ),
    );
    const statuses = burst.map((r) => r.status());

    expect(statuses.filter((s) => s === 429).length).toBeGreaterThan(0);
    expect(statuses.every((s) => s === 400 || s === 429)).toBe(true);
  } finally {
    await api.dispose();
    await sleep(2_000); // let the token bucket refill before the next spec file
  }
});
