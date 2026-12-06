import { FormEvent, useEffect, useState } from "react";
import { api, formatDate, formatPrice } from "../api";
import { Button, ButtonLink } from "../components/Button/Button";
import { Form } from "../components/Form/Form";
import { Panel } from "../components/Panel/Panel";
import { Muted, Text } from "../components/Text/Text";
import { TextField } from "../components/TextField/TextField";
import { useConfig } from "../config/ConfigContext";
import type { Booking, TicketEvent } from "../types";

export function BookPage({ eventId }: { eventId: string }) {
  const { maxTicketsPerBooking } = useConfig();
  const [event, setEvent] = useState<TicketEvent | null>(null);
  const [email, setEmail] = useState("");
  const [quantity, setQuantity] = useState(1);
  const [submitting, setSubmitting] = useState(false);
  const [booking, setBooking] = useState<Booking | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.getEvent(eventId).then(setEvent).catch((e: Error) => setError(e.message));
  }, [eventId]);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      setBooking(await api.createBooking(eventId, email, quantity));
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSubmitting(false);
    }
  }

  if (booking) {
    return (
      <Panel data-testid="booking-confirmation">
        <h1>Booking confirmed</h1>
        <p>
          {booking.quantity} ticket(s) for <strong>{event?.name ?? booking.eventId}</strong>.
        </p>
        <Text tone="muted">
          Booking id: <code data-testid="booking-id">{booking.id}</code>
        </Text>
        <Text tone="muted">A confirmation notification will appear under “My bookings” in a few seconds.</Text>
        <ButtonLink href={`#/bookings?email=${encodeURIComponent(booking.email)}`} data-testid="view-my-bookings">
          View my bookings
        </ButtonLink>
      </Panel>
    );
  }

  return (
    <Panel>
      <a href="#/events"><Muted>← All events</Muted></a>
      {event ? (
        <>
          <h1>{event.name}</h1>
          <Text tone="muted">
            {event.venue} · {formatDate(event.startsAt)} · {formatPrice(event.priceCents)} ·{" "}
            {event.availableSeats} seats left
          </Text>
        </>
      ) : (
        !error && <Text tone="muted">Loading…</Text>
      )}
      <Form onSubmit={submit} data-testid="booking-form">
        <TextField
          label="Email"
          type="email"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="you@example.com"
          data-testid="email-input"
        />
        <TextField
          label="Tickets"
          type="number"
          min={1}
          max={maxTicketsPerBooking}
          required
          value={quantity}
          onChange={(e) => setQuantity(Number(e.target.value))}
          data-testid="quantity-input"
        />
        <Button type="submit" disabled={submitting} data-testid="submit-booking">
          {submitting ? "Booking…" : "Book"}
        </Button>
      </Form>
      {error && <Text tone="error" data-testid="booking-error">{error}</Text>}
    </Panel>
  );
}
