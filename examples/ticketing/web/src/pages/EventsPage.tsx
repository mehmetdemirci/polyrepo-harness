import { useEffect, useState } from "react";
import { api } from "../api";
import { EventCard } from "../components/EventCard/EventCard";
import { Text } from "../components/Text/Text";
import type { TicketEvent } from "../types";
import styles from "./EventsPage.module.scss";

export function EventsPage() {
  const [events, setEvents] = useState<TicketEvent[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.listEvents().then(setEvents).catch((e: Error) => setError(e.message));
  }, []);

  if (error) return <Text tone="error" data-testid="events-error">{error}</Text>;
  if (!events) return <Text tone="muted">Loading events…</Text>;

  return (
    <section>
      <h1>Upcoming events</h1>
      <ul className={styles.cards} data-testid="events-list">
        {events.map((ev) => <EventCard key={ev.id} event={ev} />)}
      </ul>
    </section>
  );
}
