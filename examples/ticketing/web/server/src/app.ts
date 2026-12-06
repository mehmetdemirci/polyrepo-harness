import express from "express";
import { GatewayClient } from "./infrastructure/gatewayClient.js";
import { gatewayProxy } from "./infrastructure/gatewayProxy.js";
import { accessLog, type Log, REQUEST_ID_HEADER, requestId } from "./http/middleware.js";
import type { PublicConfig } from "./config/loadConfig.js";
import { health, overview, publicConfig, spaFallback } from "./http/routes.js";

export { REQUEST_ID_HEADER } from "./http/middleware.js";
export type { Overview } from "./application/overview.js";

export interface AppConfig {
  /** Base URL of the API gateway, e.g. http://localhost:8000. */
  gatewayUrl: string;
  /** Timeout of each upstream call made by the overview endpoint. */
  upstreamTimeoutMs: number;
  /** Directory with the built SPA (index.html + assets). */
  staticDir: string;
  /** Served as is at GET /api/config for the SPA. */
  publicConfig: PublicConfig;
  log?: Log;
}

const jsonLog: Log = (entry) => console.log(JSON.stringify(entry));

/**
 * The web server (composition root): serves the SPA, the aggregation endpoint GET /api/me/overview,
 * and proxies every other /api/* request to the API gateway unchanged.
 */
export function createApp(config: AppConfig): express.Express {
  const log = config.log ?? jsonLog;
  const gateway = new GatewayClient(config.gatewayUrl, config.upstreamTimeoutMs);
  const app = express();
  app.disable("x-powered-by");

  app.use(requestId);
  app.use(accessLog(log));

  app.get("/health", health);
  app.get("/api/config", publicConfig(config.publicConfig));
  app.get("/api/me/overview", overview(gateway));
  app.use("/api", gatewayProxy(config.gatewayUrl, (req, err) =>
    log({ msg: "gateway request failed", requestId: req.header(REQUEST_ID_HEADER), error: err.message })));

  app.use(express.static(config.staticDir));
  app.get("/{*splat}", spaFallback(config.staticDir));

  return app;
}
