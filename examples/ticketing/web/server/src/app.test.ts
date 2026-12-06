import assert from "node:assert/strict";
import { mkdtemp, rm, writeFile } from "node:fs/promises";
import http from "node:http";
import type { AddressInfo } from "node:net";
import os from "node:os";
import path from "node:path";
import { after, before, beforeEach, describe, it } from "node:test";
import { createApp, type Overview } from "./app.js";
import { loadConfig, type PublicConfig } from "./config/loadConfig.js";

const PUBLIC_CONFIG: PublicConfig = { appName: "Ticketing", environment: "test", maxTicketsPerBooking: 10 };

type Handler = (req: http.IncomingMessage, res: http.ServerResponse, body: string) => void;

/** A fake API gateway whose routes the tests swap per case; records what it receives. */
class FakeGateway {
  routes = new Map<string, Handler>();
  seen: { method: string; path: string; email: string | null; requestId?: string; body: string }[] = [];
  private server = http.createServer((req, res) => {
    let body = "";
    req.on("data", (chunk) => (body += chunk));
    req.on("end", () => {
      const url = new URL(req.url ?? "/", "http://fake");
      this.seen.push({
        method: req.method ?? "",
        path: url.pathname,
        email: url.searchParams.get("email"),
        requestId: req.headers["x-request-id"] as string | undefined,
        body,
      });
      const handler = this.routes.get(`${req.method} ${url.pathname}`);
      if (handler) handler(req, res, body);
      else res.writeHead(404).end();
    });
  });

  async start(): Promise<string> {
    await new Promise<void>((resolve) => this.server.listen(0, "127.0.0.1", resolve));
    return `http://127.0.0.1:${(this.server.address() as AddressInfo).port}`;
  }

  stop(): Promise<void> {
    this.server.closeAllConnections();
    return new Promise((resolve) => this.server.close(() => resolve()));
  }
}

const json = (status: number, body: unknown, headers: Record<string, string> = {}): Handler => (_req, res) => {
  res.writeHead(status, { "content-type": "application/json", ...headers }).end(JSON.stringify(body));
};

const status = (code: number): Handler => (_req, res) => res.writeHead(code).end();

describe("web server", () => {
  const gateway = new FakeGateway();
  let server: http.Server;
  let baseUrl: string;
  let staticDir: string;

  async function startApp(upstreamTimeoutMs = 1_000): Promise<void> {
    if (server) await new Promise((resolve) => server.close(resolve));
    const app = createApp({ gatewayUrl: gatewayBase, upstreamTimeoutMs, staticDir, publicConfig: PUBLIC_CONFIG, log: () => {} });
    server = app.listen(0, "127.0.0.1");
    await new Promise((resolve) => server.once("listening", resolve));
    baseUrl = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  }

  let gatewayBase: string;

  before(async () => {
    gatewayBase = await gateway.start();
    staticDir = await mkdtemp(path.join(os.tmpdir(), "web-static-"));
    await writeFile(path.join(staticDir, "index.html"), "<!doctype html><title>Ticketing</title>");
    await writeFile(path.join(staticDir, "app.js"), "console.log('app');");
    await startApp();
  });

  after(async () => {
    server.closeAllConnections();
    await new Promise((resolve) => server.close(resolve));
    await gateway.stop();
    await rm(staticDir, { recursive: true, force: true });
  });

  beforeEach(() => {
    gateway.routes.clear();
    gateway.seen = [];
  });

  describe("GET /api/me/overview", () => {
    it("combines bookings and notifications from the gateway", async () => {
      gateway.routes.set("GET /api/bookings", json(200, [{ id: "b-1", eventId: "evt-1", quantity: 2 }]));
      gateway.routes.set("GET /api/notifications", json(200, [{ eventId: "m-1", bookingId: "b-1" }]));

      const res = await fetch(`${baseUrl}/api/me/overview?email=Alice@Example.com`);
      const body = (await res.json()) as Overview;

      assert.equal(res.status, 200);
      assert.deepEqual(body, {
        email: "alice@example.com",
        bookings: [{ id: "b-1", eventId: "evt-1", quantity: 2 }],
        notifications: [{ eventId: "m-1", bookingId: "b-1" }],
        degraded: false,
      });
      assert.deepEqual(gateway.seen.map((s) => s.path).sort(), ["/api/bookings", "/api/notifications"]);
      assert.ok(gateway.seen.every((s) => s.email === "alice@example.com"));
    });

    it("returns a partial result when notifications fail", async () => {
      gateway.routes.set("GET /api/bookings", json(200, [{ id: "b-1" }]));
      gateway.routes.set("GET /api/notifications", status(500));

      const res = await fetch(`${baseUrl}/api/me/overview?email=a@example.com`);
      const body = (await res.json()) as Overview;

      assert.equal(res.status, 200);
      assert.equal(body.degraded, true);
      assert.deepEqual(body.bookings, [{ id: "b-1" }]);
      assert.deepEqual(body.notifications, []);
      assert.match(body.errors?.notifications ?? "", /500/);
      assert.equal(body.errors?.bookings, undefined);
    });

    it("applies the per-call timeout to a slow upstream", async () => {
      await startApp(100);
      try {
        gateway.routes.set("GET /api/bookings", (_req, res) => {
          const timer = setTimeout(() => json(200, [])(_req, res, ""), 2_000);
          res.on("close", () => clearTimeout(timer));
        });
        gateway.routes.set("GET /api/notifications", json(200, [{ eventId: "m-1" }]));

        const started = Date.now();
        const res = await fetch(`${baseUrl}/api/me/overview?email=a@example.com`);
        const body = (await res.json()) as Overview;

        assert.ok(Date.now() - started < 1_000, "per-call timeout not applied");
        assert.equal(res.status, 200);
        assert.equal(body.degraded, true);
        assert.match(body.errors?.bookings ?? "", /timed out/);
        assert.deepEqual(body.notifications, [{ eventId: "m-1" }]);
      } finally {
        await startApp();
      }
    });

    it("returns 502 when both upstreams fail", async () => {
      gateway.routes.set("GET /api/bookings", status(503));
      gateway.routes.set("GET /api/notifications", json(200, { not: "an array" }));

      const res = await fetch(`${baseUrl}/api/me/overview?email=a@example.com`);
      const body = (await res.json()) as Overview;

      assert.equal(res.status, 502);
      assert.equal(body.degraded, true);
      assert.deepEqual(Object.keys(body.errors ?? {}).sort(), ["bookings", "notifications"]);
    });

    it("requires an email and does not call upstreams without one", async () => {
      const res = await fetch(`${baseUrl}/api/me/overview`);
      assert.equal(res.status, 400);
      assert.equal(gateway.seen.length, 0);
    });

    it("propagates X-Request-Id to both upstream calls", async () => {
      gateway.routes.set("GET /api/bookings", json(200, []));
      gateway.routes.set("GET /api/notifications", json(200, []));

      const res = await fetch(`${baseUrl}/api/me/overview?email=a@example.com`, {
        headers: { "X-Request-Id": "req-123" },
      });

      assert.equal(res.headers.get("x-request-id"), "req-123");
      assert.deepEqual(gateway.seen.map((s) => s.requestId), ["req-123", "req-123"]);
    });

    it("generates X-Request-Id when missing", async () => {
      gateway.routes.set("GET /api/bookings", json(200, []));
      gateway.routes.set("GET /api/notifications", json(200, []));

      const res = await fetch(`${baseUrl}/api/me/overview?email=a@example.com`);
      const id = res.headers.get("x-request-id") ?? "";

      assert.match(id, /^[0-9a-f]{32}$/);
      assert.deepEqual(gateway.seen.map((s) => s.requestId), [id, id]);
    });
  });

  describe("proxy for other /api/* requests", () => {
    it("forwards method, path, query and body and returns status, headers and body unchanged", async () => {
      gateway.routes.set("POST /api/bookings", (_req, res, body) => {
        res.writeHead(409, { "content-type": "application/problem+json", "x-custom": "yes" })
          .end(JSON.stringify({ title: "Not enough seats", echo: JSON.parse(body) }));
      });

      const res = await fetch(`${baseUrl}/api/bookings?trace=1`, {
        method: "POST",
        headers: { "content-type": "application/json", "X-Request-Id": "req-9" },
        body: JSON.stringify({ eventId: "evt-1", email: "a@example.com", quantity: 5 }),
      });

      assert.equal(res.status, 409);
      assert.equal(res.headers.get("content-type"), "application/problem+json");
      assert.equal(res.headers.get("x-custom"), "yes");
      assert.deepEqual(await res.json(), {
        title: "Not enough seats",
        echo: { eventId: "evt-1", email: "a@example.com", quantity: 5 },
      });
      assert.equal(gateway.seen[0].method, "POST");
      assert.equal(gateway.seen[0].path, "/api/bookings");
      assert.equal(gateway.seen[0].requestId, "req-9");
    });

    it("passes through GET responses such as the events list", async () => {
      gateway.routes.set("GET /api/events", json(200, [{ id: "evt-1" }]));

      const res = await fetch(`${baseUrl}/api/events`);

      assert.equal(res.status, 200);
      assert.deepEqual(await res.json(), [{ id: "evt-1" }]);
    });

    it("returns 502 when the gateway is unreachable", async () => {
      const app = createApp({ gatewayUrl: "http://127.0.0.1:1", upstreamTimeoutMs: 500, staticDir, publicConfig: PUBLIC_CONFIG, log: () => {} });
      const unreachable = app.listen(0, "127.0.0.1");
      await new Promise((resolve) => unreachable.once("listening", resolve));
      try {
        const res = await fetch(`http://127.0.0.1:${(unreachable.address() as AddressInfo).port}/api/events`);
        assert.equal(res.status, 502);
      } finally {
        await new Promise((resolve) => unreachable.close(resolve));
      }
    });
  });

  describe("runtime config", () => {
    it("serves the public config at GET /api/config, uncached", async () => {
      const res = await fetch(`${baseUrl}/api/config`);
      assert.equal(res.status, 200);
      assert.equal(res.headers.get("cache-control"), "no-store");
      assert.deepEqual(await res.json(), PUBLIC_CONFIG);
      assert.equal(gateway.seen.length, 0);
    });

    it("loads every shipped config.<env>.json and keeps server settings out of the public part", () => {
      const configDir = path.resolve(process.cwd(), "server/config");
      for (const env of ["dev", "docker"]) {
        const config = loadConfig(configDir, env);
        assert.equal(config.public.environment, env);
        assert.ok(!("gatewayUrl" in config.public));
      }
    });

    it("refuses a missing file, a bad env name and a missing key", async () => {
      const dir = await mkdtemp(path.join(os.tmpdir(), "web-config-"));
      try {
        assert.throws(() => loadConfig(dir, "staging"), /config file not found/);
        assert.throws(() => loadConfig(dir, "../etc"), /not a valid environment name/);
        await writeFile(path.join(dir, "config.broken.json"), JSON.stringify({ server: { gatewayUrl: "http://x" }, public: PUBLIC_CONFIG }));
        assert.throws(() => loadConfig(dir, "broken"), /'upstreamTimeoutMs' must be a positive integer/);
      } finally {
        await rm(dir, { recursive: true, force: true });
      }
    });
  });

  describe("static files and health", () => {
    it("serves GET /health", async () => {
      const res = await fetch(`${baseUrl}/health`);
      assert.equal(res.status, 200);
      assert.deepEqual(await res.json(), { status: "ok" });
    });

    it("serves built assets", async () => {
      const res = await fetch(`${baseUrl}/app.js`);
      assert.equal(res.status, 200);
      assert.match(await res.text(), /console\.log/);
    });

    it("falls back to index.html for client-side routes", async () => {
      const res = await fetch(`${baseUrl}/bookings/anything`);
      assert.equal(res.status, 200);
      assert.match(await res.text(), /<title>Ticketing<\/title>/);
    });
  });
});
