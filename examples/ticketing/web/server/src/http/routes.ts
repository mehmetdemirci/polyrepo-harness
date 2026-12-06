import path from "node:path";
import type { RequestHandler } from "express";
import type { PublicConfig } from "../config/loadConfig.js";
import { getOverview, normalizeEmail, type OverviewSources } from "../application/overview.js";
import { REQUEST_ID_HEADER } from "./middleware.js";

/** GET /health */
export const health: RequestHandler = (_req, res) => {
  res.json({ status: "ok" });
};

/** GET /api/config: the public part of config.<APP_ENV>.json, read once at startup. */
export function publicConfig(config: PublicConfig): RequestHandler {
  return (_req, res) => {
    res.set("Cache-Control", "no-store").json(config);
  };
}

/**
 * GET /api/me/overview?email= — 400 without an email; 200 with the (possibly degraded) overview;
 * 502 when both lists failed.
 */
export function overview(sources: OverviewSources): RequestHandler {
  return async (req, res) => {
    const raw = typeof req.query.email === "string" ? req.query.email : "";
    const email = normalizeEmail(raw);
    if (!email) {
      res.status(400).json({ error: "email query parameter is required" });
      return;
    }

    const result = await getOverview(sources, email, req.header(REQUEST_ID_HEADER) ?? "");
    res.status(result.allFailed ? 502 : 200).json(result.overview);
  };
}

/** Client-side routes: everything not served as a file gets the SPA's index.html. */
export function spaFallback(staticDir: string): RequestHandler {
  return (_req, res) => {
    res.sendFile(path.join(staticDir, "index.html"), (err) => {
      if (err && !res.headersSent) res.status(404).type("text/plain").send("Not found");
    });
  };
}
