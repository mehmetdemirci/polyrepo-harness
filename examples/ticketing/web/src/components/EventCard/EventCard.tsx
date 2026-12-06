import { formatDate, formatPrice } from "../../api";
import type { TicketEvent } from "../../types";
import { ButtonLink } from "../Button/Button";
import { Muted } from "../Text/Text";
import styles from "./EventCard.module.scss";

export function EventCard({ event }: { event: TicketEvent }) {
  return (
    <li className={styles.card} data-testid="event-card" data-event-id={event.id}>
      <h2 data-testid="event-name">{event.name}</h2>
      <p><Muted>{event.venue} · {formatDate(event.startsAt)}</Muted></p>
      <p>
        <span data-testid="event-seats">{event.availableSeats}</span> of {event.capacity} seats left ·{" "}
        {formatPrice(event.priceCents)}
      </p>
      {event.availableSeats > 0 ? (
        <ButtonLink href={`#/book/${encodeURIComponent(event.id)}`} data-testid="book-button">
          Book tickets
        </ButtonLink>
      ) : (
        <span className={styles.soldOut}>Sold out</span>
      )}
    </li>
  );
}
