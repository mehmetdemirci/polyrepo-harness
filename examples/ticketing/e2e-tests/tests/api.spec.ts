import { APIRequestContext, expect, test } from "@playwright/test";
import { apiContext, listEvents, uniqueEmail } from "./helpers";

let api: APIRequestContext;

test.beforeAll(async () => {
  api = await apiContext();
});

test.afterAll(async () => {
  await api.dispose();
});

test.describe("API via KrakenD", () => {
  test("lists seeded events", async () => {
    const events = await listEvents(api);

    expect(events.length).toBeGreaterThanOrEqual(5);
    for (const ev of events) {
      expect(ev).toEqual(
        expect.objectContaining({
          id: expect.any(String),
          name: expect.any(String),
          availableSeats: expect.any(Number),
          capacity: expect.any(Number),
        }),
      );
    }
  });

  test("gets one event and 404s for an unknown one", async () => {
    const [first] = await listEvents(api);
    const res = await api.get(`/api/events/${first.id}`);
    expect(res.status()).toBe(200);
    expect((await res.json()).id).toBe(first.id);

    const missing = await api.get("/api/events/does-not-exist");
    expect(missing.status()).toBe(404);
  });

  test("books tickets (happy path) and finds the booking by email", async () => {
    const events = await listEvents(api);
    const event = events.find((e) => e.availableSeats >= 10)!;
    expect(event, "an event with free seats").toBeTruthy();
    const email = uniqueEmail("api");

    const res = await api.post("/api/bookings", { data: { eventId: event.id, email, quantity: 2 } });
    expect(res.status()).toBe(201);
    const booking = await res.json();
    expect(booking).toEqual(
      expect.objectContaining({ eventId: event.id, email, quantity: 2, status: "confirmed" }),
    );

    const after = await (await api.get(`/api/events/${event.id}`)).json();
    expect(after.availableSeats).toBeLessThanOrEqual(event.availableSeats - 2);

    const list = await api.get(`/api/bookings?email=${encodeURIComponent(email)}`);
    expect(list.status()).toBe(200);
    expect((await list.json()).map((b: { id: string }) => b.id)).toContain(booking.id);
  });

  test("returns 409 when booking more seats than are left", async () => {
    const events = await listEvents(api);
    // The seed contains a nearly sold-out event (fewer than 10 seats left).
    const scarce = events.find((e) => e.availableSeats < 10);
    expect(scarce, "an event with fewer than 10 seats left").toBeTruthy();

    const res = await api.post("/api/bookings", {
      data: { eventId: scarce!.id, email: uniqueEmail("overbook"), quantity: scarce!.availableSeats + 1 },
    });
    expect(res.status()).toBe(409);
    const problem = await res.json();
    expect(problem.title).toBe("Not enough seats");

    const after = await (await api.get(`/api/events/${scarce!.id}`)).json();
    expect(after.availableSeats).toBe(scarce!.availableSeats);
  });

  for (const quantity of [0, -1, 11]) {
    test(`returns 400 for invalid quantity ${quantity}`, async () => {
      const [event] = await listEvents(api);
      const res = await api.post("/api/bookings", {
        data: { eventId: event.id, email: uniqueEmail("invalid"), quantity },
      });
      expect(res.status()).toBe(400);
      const problem = await res.json();
      expect(problem.errors).toHaveProperty("quantity");
    });
  }

  test("returns 400 for an invalid email", async () => {
    const [event] = await listEvents(api);
    const res = await api.post("/api/bookings", { data: { eventId: event.id, email: "nope", quantity: 1 } });
    expect(res.status()).toBe(400);
  });

  test("notifications require an email", async () => {
    const res = await api.get("/api/notifications");
    expect(res.status()).toBe(400);
  });
});
