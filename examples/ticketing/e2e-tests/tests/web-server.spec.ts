import { APIRequestContext, expect, test } from "@playwright/test";
import { apiContext, listEvents, uniqueEmail, webContext } from "./helpers";

let api: APIRequestContext;
let web: APIRequestContext;

test.beforeAll(async () => {
  api = await apiContext();
  web = await webContext();
});

test.afterAll(async () => {
  await api.dispose();
  await web.dispose();
});

test.describe("web server", () => {
  test("serves health and the SPA", async () => {
    expect((await web.get("/health")).status()).toBe(200);

    const index = await web.get("/");
    expect(index.status()).toBe(200);
    expect(await index.text()).toContain('<div id="root">');
  });

  test("proxies other /api calls to the gateway unchanged", async () => {
    const viaWeb = await web.get("/api/events");
    expect(viaWeb.status()).toBe(200);
    expect(await viaWeb.json()).toEqual(await listEvents(api));

    const missing = await web.get("/api/events/does-not-exist");
    expect(missing.status()).toBe(404);
  });

  test("overview requires an email", async () => {
    const res = await web.get("/api/me/overview");
    expect(res.status()).toBe(400);
  });

  test("overview aggregates the booking and, asynchronously, its notification", async () => {
    const event = (await listEvents(api)).find((e) => e.availableSeats >= 10)!;
    const email = uniqueEmail("overview");
    const created = await api.post("/api/bookings", { data: { eventId: event.id, email, quantity: 1 } });
    expect(created.status()).toBe(201);
    const booking = await created.json();

    await expect
      .poll(
        async () => {
          const res = await web.get(`/api/me/overview?email=${encodeURIComponent(email)}`);
          expect(res.status()).toBe(200);
          const body = await res.json();
          expect(body.degraded).toBe(false);
          expect(body.bookings.map((b: { id: string }) => b.id)).toEqual([booking.id]);
          return body.notifications.map((n: { bookingId: string }) => n.bookingId);
        },
        { timeout: 15_000, intervals: [500, 1_000] },
      )
      .toEqual([booking.id]);
  });
});
