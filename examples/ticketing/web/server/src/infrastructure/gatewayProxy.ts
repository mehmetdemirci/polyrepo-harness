import http from "node:http";
import https from "node:https";
import type { Request, RequestHandler } from "express";

// Hop-by-hop headers are connection-specific and must not be forwarded by a proxy.
const HOP_BY_HOP = new Set([
  "connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
  "te", "trailer", "transfer-encoding", "upgrade",
]);

function endToEndHeaders(headers: http.IncomingHttpHeaders): http.OutgoingHttpHeaders {
  const out: http.OutgoingHttpHeaders = {};
  for (const [name, value] of Object.entries(headers)) {
    if (value !== undefined && !HOP_BY_HOP.has(name)) out[name] = value;
  }
  return out;
}

/** Streams any /api/* request to the gateway and its response back unchanged (status, headers, body). */
export function gatewayProxy(gatewayUrl: string, onError: (req: Request, err: Error) => void): RequestHandler {
  const target = new URL(gatewayUrl);
  const client = target.protocol === "https:" ? https : http;
  const basePath = target.pathname.replace(/\/+$/, "");

  return (req, res) => {
    const headers = endToEndHeaders(req.headers);
    headers.host = target.host;
    const forwardedFor = req.header("x-forwarded-for");
    headers["x-forwarded-for"] = forwardedFor ? `${forwardedFor}, ${req.socket.remoteAddress}` : req.socket.remoteAddress;

    const upstream = client.request(
      {
        protocol: target.protocol,
        hostname: target.hostname,
        port: target.port,
        method: req.method,
        path: basePath + req.originalUrl,
        headers,
      },
      (upstreamRes) => {
        res.writeHead(upstreamRes.statusCode ?? 502, endToEndHeaders(upstreamRes.headers));
        upstreamRes.pipe(res);
      },
    );
    upstream.on("error", (err) => {
      onError(req, err);
      if (!res.headersSent) res.status(502).json({ error: "api-gateway unavailable" });
      else res.destroy(err);
    });
    req.pipe(upstream);
  };
}
