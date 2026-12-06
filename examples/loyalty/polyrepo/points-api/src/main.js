import { createApp } from "./http.js";
import { openStore } from "./store.js";

const port = Number(process.env.PORT ?? 8101);
const store = await openStore(process.env.MONGO_URI ?? "mongodb://localhost:27017/?directConnection=true");
createApp(store).listen(port, () => console.log(`points-api listening on ${port}`));
