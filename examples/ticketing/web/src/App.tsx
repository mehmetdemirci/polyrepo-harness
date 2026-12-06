import { useEffect, useState } from "react";
import styles from "./App.module.scss";
import { AppHeader } from "./components/AppHeader/AppHeader";
import { BookPage } from "./pages/BookPage";
import { EventsPage } from "./pages/EventsPage";
import { MyBookingsPage } from "./pages/MyBookingsPage";

// Minimal hash router: #/events, #/book/<eventId>, #/bookings?email=<email>
interface Route {
  path: string[];
  query: URLSearchParams;
}

function parseHash(): Route {
  const raw = window.location.hash.replace(/^#\/?/, "");
  const [path, query = ""] = raw.split("?");
  return { path: path.split("/").filter(Boolean), query: new URLSearchParams(query) };
}

export function App() {
  const [route, setRoute] = useState<Route>(parseHash);

  useEffect(() => {
    const onChange = () => setRoute(parseHash());
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);

  const [page, param] = route.path;
  let content;
  if (page === "book" && param) content = <BookPage eventId={decodeURIComponent(param)} />;
  else if (page === "bookings") content = <MyBookingsPage initialEmail={route.query.get("email") ?? ""} />;
  else content = <EventsPage />;

  return (
    <div className={styles.app}>
      <AppHeader active={page === "bookings" ? "bookings" : "events"} />
      <main>{content}</main>
    </div>
  );
}
