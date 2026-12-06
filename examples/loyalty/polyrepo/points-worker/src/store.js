import { MongoClient } from "mongodb";

// Collection `points` (database `loyalty`), owned by this worker: one document per booking, keyed by bookingId,
// so a redelivered message never awards twice.
export async function openStore(uri, dbName = "loyalty") {
  const client = await new MongoClient(uri).connect();
  const points = client.db(dbName).collection("points");
  await points.createIndex({ email: 1 });
  return {
    /** Returns false when the booking already earned its points. */
    async award(booking, amount, now = new Date()) {
      try {
        await points.insertOne({ _id: booking.bookingId, email: booking.email, eventId: booking.eventId, points: amount, awardedAt: now });
        return true;
      } catch (err) {
        if (err?.code === 11000) return false; // duplicate key: already awarded
        throw err;
      }
    },
    close: () => client.close(),
  };
}
