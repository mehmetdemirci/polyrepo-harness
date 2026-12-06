import { APIRequestContext, expect, request } from "@playwright/test";
import { API_URL, BASE_URL } from "../playwright.config";

export interface TicketEvent {
  id: string;
  name: string;
  availableSeats: number;
  capacity: number;
}

/** Requests to the KrakenD api-gateway. */
export async function apiContext(): Promise<APIRequestContext> {
  return request.newContext({ baseURL: API_URL });
}

/** Requests to the web server (SPA + /api/me/overview + /api proxy to the gateway). */
export async function webContext(): Promise<APIRequestContext> {
  return request.newContext({ baseURL: BASE_URL });
}

export function uniqueEmail(prefix: string): string {
  return `${prefix}-${Date.now()}-${Math.floor(Math.random() * 1e6)}@example.com`;
}

export async function listEvents(api: APIRequestContext): Promise<TicketEvent[]> {
  const res = await api.get("/api/events");
  expect(res.status()).toBe(200);
  return (await res.json()) as TicketEvent[];
}

/** Plain delay, e.g. to let the gateway's rate-limit bucket refill. */
export async function sleep(ms: number): Promise<void> {
  await new Promise((r) => setTimeout(r, ms));
}
