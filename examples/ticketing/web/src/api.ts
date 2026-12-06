import type { Booking, Overview, TicketEvent } from "./types";

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/api${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
  });
  const text = await res.text();
  const body = text ? JSON.parse(text) : undefined;
  if (!res.ok) {
    // Errors are either RFC 7807 problem details ({ title, detail, errors }) or { error }.
    const fieldErrors = body?.errors ? Object.values(body.errors as Record<string, string[]>).flat().join(", ") : "";
    const message = body?.detail || fieldErrors || body?.title || body?.error || `Request failed (${res.status})`;
    throw new ApiError(res.status, message);
  }
  return body as T;
}

export const api = {
  listEvents: () => request<TicketEvent[]>("/events"),
  getEvent: (id: string) => request<TicketEvent>(`/events/${encodeURIComponent(id)}`),
  createBooking: (eventId: string, email: string, quantity: number) =>
    request<Booking>("/bookings", {
      method: "POST",
      body: JSON.stringify({ eventId, email, quantity }),
    }),
  overview: (email: string) => request<Overview>(`/me/overview?email=${encodeURIComponent(email)}`),
};

export const formatPrice = (cents: number) => `$${(cents / 100).toFixed(2)}`;
export const formatDate = (iso: string) =>
  new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
