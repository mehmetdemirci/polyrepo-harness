import { useConfig } from "../../config/ConfigContext";
import styles from "./AppHeader.module.scss";

export type Section = "events" | "bookings";

const LINKS: { section: Section; href: string; label: string; testId: string }[] = [
  { section: "events", href: "#/events", label: "Events", testId: "nav-events" },
  { section: "bookings", href: "#/bookings", label: "My bookings", testId: "nav-my-bookings" },
];

export function AppHeader({ active }: { active: Section }) {
  const { appName } = useConfig();
  return (
    <header className={styles.header}>
      <a className={styles.brand} href="#/events">{appName}</a>
      <nav>
        {LINKS.map((l) => (
          <a
            key={l.section}
            href={l.href}
            data-testid={l.testId}
            className={`${styles.link} ${l.section === active ? styles.active : ""}`}
          >
            {l.label}
          </a>
        ))}
      </nav>
    </header>
  );
}
