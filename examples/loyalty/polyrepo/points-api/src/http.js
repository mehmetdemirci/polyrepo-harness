import { createServer } from "node:http";
import { normalizeEmail } from "./points.js";

// GET /healthz, GET /points/{email} -> { email, points }
export function createApp(store) {
  return createServer(async (req, res) => {
    const send = (status, body) => {
      res.writeHead(status, { "content-type": "application/json" });
      res.end(JSON.stringify(body));
    };
    const url = new URL(req.url, "http://localhost");
    if (req.method === "GET" && url.pathname === "/healthz") return send(200, { status: "ok" });
    const match = url.pathname.match(/^\/points\/([^/]+)$/);
    if (req.method === "GET" && match) {
      let raw;
      try {
        raw = decodeURIComponent(match[1]);
      } catch {
        return send(400, { error: "malformed email" }); // /points/%E0%A4%A: not a URI escape
      }
      const email = normalizeEmail(raw);
      if (!email.includes("@")) return send(400, { error: "email required" });
      try {
        return send(200, { email, points: await store.balance(email) });
      } catch {
        return send(503, { error: "points store unavailable" });
      }
    }
    send(404, { error: "not found" });
  });
}
