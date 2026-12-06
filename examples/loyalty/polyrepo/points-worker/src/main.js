import { consume } from "./consumer.js";
import { openStore } from "./store.js";

const store = await openStore(process.env.MONGO_URI ?? "mongodb://localhost:27017/?directConnection=true");
await consume(process.env.RABBITMQ_URI ?? "amqp://guest:guest@localhost:5672/", store);
console.log("points-worker consuming");
