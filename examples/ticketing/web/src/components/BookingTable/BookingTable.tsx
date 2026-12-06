import { formatDate } from "../../api";
import type { Booking } from "../../types";
import styles from "./BookingTable.module.scss";

const COLUMNS = ["Booking", "Event", "Tickets", "Booked at", "Status"];

export function BookingTable({ bookings }: { bookings: Booking[] }) {
  return (
    <table className={styles.table} data-testid="bookings-list">
      <thead>
        <tr>{COLUMNS.map((c) => <th key={c}>{c}</th>)}</tr>
      </thead>
      <tbody>
        {bookings.map((b) => (
          <tr key={b.id} data-testid="booking-row" data-booking-id={b.id}>
            <td><code>{b.id.slice(0, 8)}</code></td>
            <td>{b.eventId}</td>
            <td>{b.quantity}</td>
            <td>{formatDate(b.bookedAt)}</td>
            <td>{b.status}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
