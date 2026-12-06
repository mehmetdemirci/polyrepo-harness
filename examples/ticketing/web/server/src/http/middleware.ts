import { randomBytes } from "node:crypto";
import type { NextFunction, Request, RequestHandler, Response } from "express";

export const REQUEST_ID_HEADER = "x-request-id";

export type Log = (entry: Record<string, unknown>) => void;

/** Reuses the caller's X-Request-Id or generates one, and echoes it on the response. */
export function requestId(req: Request, res: Response, next: NextFunction): void {
  let id = req.header(REQUEST_ID_HEADER);
  if (!id) {
    id = randomBytes(16).toString("hex");
    req.headers[REQUEST_ID_HEADER] = id;
  }
  res.setHeader("X-Request-Id", id);
  next();
}

/** One JSON access-log line per request. */
export function accessLog(log: Log): RequestHandler {
  return (req, res, next) => {
    const start = process.hrtime.bigint();
    res.on("finish", () => {
      log({
        msg: "request",
        requestId: req.header(REQUEST_ID_HEADER),
        method: req.method,
        path: req.path,
        status: res.statusCode,
        durationMs: Number((process.hrtime.bigint() - start) / 1_000_000n),
      });
    });
    next();
  };
}
