import type { OverviewSources } from "../application/overview.js";

/** Reads the lists behind the overview from the API gateway, each call with its own timeout. */
export class GatewayClient implements OverviewSources {
  private readonly base: string;

  constructor(gatewayUrl: string, private readonly timeoutMs: number) {
    this.base = gatewayUrl.replace(/\/+$/, "");
  }

  listBookings(email: string, requestId: string): Promise<unknown[]> {
    return this.fetchList(`/api/bookings?${new URLSearchParams({ email }).toString()}`, requestId);
  }

  listNotifications(email: string, requestId: string): Promise<unknown[]> {
    return this.fetchList(`/api/notifications?${new URLSearchParams({ email }).toString()}`, requestId);
  }

  /** GETs a JSON array from the gateway with a per-call timeout. */
  private async fetchList(pathAndQuery: string, requestIdValue: string): Promise<unknown[]> {
    const timeoutMs = this.timeoutMs;
    let response: globalThis.Response;
    let body: unknown;
    try {
      response = await fetch(`${this.base}${pathAndQuery}`, {
        headers: { accept: "application/json", "x-request-id": requestIdValue },
        signal: AbortSignal.timeout(timeoutMs),
      });
      if (response.status !== 200) {
        await response.body?.cancel();
        throw new UpstreamError(`upstream returned ${response.status}`);
      }
      body = await response.json();
    } catch (err) {
      if (err instanceof UpstreamError) throw err;
      if (err instanceof Error && err.name === "TimeoutError") throw new UpstreamError(`upstream timed out after ${timeoutMs}ms`);
      if (err instanceof SyntaxError) throw new UpstreamError("upstream returned invalid JSON");
      throw new UpstreamError(`upstream unavailable: ${errorMessage(err)}`);
    }
    if (!Array.isArray(body)) throw new UpstreamError("upstream returned a non-array JSON body");
    return body;
  }
}

export class UpstreamError extends Error {}

const errorMessage = (err: unknown) => (err instanceof Error ? err.message : String(err));
