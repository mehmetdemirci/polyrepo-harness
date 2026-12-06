import { formatDate } from "../../api";
import type { Notification } from "../../types";
import { Muted } from "../Text/Text";
import styles from "./NotificationList.module.scss";

export function NotificationList({ notifications }: { notifications: Notification[] }) {
  return (
    <ul className={styles.list} data-testid="notifications-list">
      {notifications.map((n) => (
        <li key={n.eventId} className={styles.item} data-testid="notification-row" data-booking-id={n.bookingId}>
          <span>{n.message}</span>
          <Muted>{formatDate(n.createdAt)}</Muted>
        </li>
      ))}
    </ul>
  );
}
