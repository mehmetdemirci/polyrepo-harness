import { createServer } from "node:http";
import { normalizeEmail } from "./points.js";

const DEFAULT_LIMIT = 100;
const MAX_LIMIT = 500;

// GET /healthz, GET /points/{email} -> { email, points },
// GET /points/{email}/history?limit= -> { email, history: [{ bookingId, eventId, points, awardedAt }] }, newest first
export function createApp(store) {
  return createServer(async (req, res) => {
    const send = (status, body) => {
      res.writeHead(status, { "content-type": "application/json" });
      res.end(JSON.stringify(body));
    };
    const url = new URL(req.url, "http://localhost");
    if (req.method === "GET" && url.pathname === "/healthz") return send(200, { status: "ok" });
    const match = url.pathname.match(/^\/points\/([^/]+)(\/history)?$/);
    if (req.method === "GET" && match) {
      let raw;
      try {
        raw = decodeURIComponent(match[1]);
      } catch {
        return send(400, { error: "malformed email" }); // /points/%E0%A4%A: not a URI escape
      }
      const email = normalizeEmail(raw);
      if (!email.includes("@")) return send(400, { error: "email required" });
      let limit = DEFAULT_LIMIT;
      // an empty ?limit= (a blank form field) counts as absent: the default applies
      if (match[2] && url.searchParams.get("limit")) {
        const text = url.searchParams.get("limit");
        limit = /^\d+$/.test(text) ? Number(text) : NaN;
        if (!(limit >= 1 && limit <= MAX_LIMIT)) return send(400, { error: `limit must be an integer from 1 to ${MAX_LIMIT}` });
      }
      try {
        if (!match[2]) return send(200, { email, points: await store.balance(email) });
        const rows = await store.history(email, limit);
        return send(200, { email, history: rows.map((r) => ({ ...r, awardedAt: new Date(r.awardedAt).toISOString() })) });
      } catch {
        return send(503, { error: "points store unavailable" });
      }
    }
    send(404, { error: "not found" });
  });
}
