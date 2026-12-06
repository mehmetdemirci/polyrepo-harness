// Points rules: a confirmed booking earns POINTS_PER_SEAT for each seat, once per booking.
export const POINTS_PER_SEAT = 10;

export function normalizeEmail(email) {
  return String(email).trim().toLowerCase();
}

/** Parses a booking.created message body; throws on anything that can't earn points. */
export function parseBookingCreated(body) {
  const msg = JSON.parse(typeof body === "string" ? body : body.toString("utf8"));
  const { bookingId, eventId, email, quantity, bookedAt } = msg ?? {};
  if (!bookingId || !eventId || !email || !bookedAt) throw new Error("booking.created without bookingId, eventId, email or bookedAt");
  if (!Number.isInteger(quantity) || quantity < 1) throw new Error(`booking.created with an invalid quantity: ${quantity}`);
  return { bookingId, eventId, email: normalizeEmail(email), quantity, bookedAt };
}

export function pointsFor(booking) {
  return booking.quantity * POINTS_PER_SEAT;
}
