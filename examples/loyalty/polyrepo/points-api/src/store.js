import { MongoClient } from "mongodb";

// Reads the `points` collection (database `loyalty`) that points-worker writes.
export async function openStore(uri, dbName = "loyalty") {
  const client = await new MongoClient(uri).connect();
  const store = createStore(client.db(dbName).collection("points"));
  return { ...store, close: () => client.close() };
}

// The queries, over any collection-like object (a fake one in tests).
export function createStore(points) {
  return {
    async balance(email) {
      const [row] = await points.aggregate([{ $match: { email } }, { $group: { _id: null, total: { $sum: "$points" } } }]).toArray();
      return row?.total ?? 0;
    },
    // One row per booking (`_id` is the bookingId), newest first; `_id` breaks ties so the order is stable.
    async history(email, limit) {
      const docs = await points.find({ email }).sort({ awardedAt: -1, _id: 1 }).limit(limit).toArray();
      return docs.map((d) => ({ bookingId: d._id, eventId: d.eventId, points: d.points, awardedAt: d.awardedAt }));
    },
  };
}
