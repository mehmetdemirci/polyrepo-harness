/** Mirrors PublicConfig in server/src/config/loadConfig.ts: what GET /api/config returns. */
export interface RuntimeConfig {
  appName: string;
  environment: string;
  maxTicketsPerBooking: number;
}

/** Used when /api/config can't be reached, so the app still renders. */
export const FALLBACK_CONFIG: RuntimeConfig = { appName: "Ticketing", environment: "unknown", maxTicketsPerBooking: 10 };

let pending: Promise<RuntimeConfig> | null = null;

/** Fetches /api/config once per page load; later calls share the same promise. */
export function loadRuntimeConfig(): Promise<RuntimeConfig> {
  pending ??= fetch("/api/config")
    .then((res) => (res.ok ? (res.json() as Promise<RuntimeConfig>) : FALLBACK_CONFIG))
    .catch(() => FALLBACK_CONFIG);
  return pending;
}
