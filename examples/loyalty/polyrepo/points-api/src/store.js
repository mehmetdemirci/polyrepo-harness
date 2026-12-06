import { MongoClient } from "mongodb";

// Reads the `points` collection (database `loyalty`) that points-worker writes.
export async function openStore(uri, dbName = "loyalty") {
  const client = await new MongoClient(uri).connect();
  const points = client.db(dbName).collection("points");
  return {
    async balance(email) {
      const [row] = await points.aggregate([{ $match: { email } }, { $group: { _id: null, total: { $sum: "$points" } } }]).toArray();
      return row?.total ?? 0;
    },
    close: () => client.close(),
  };
}
