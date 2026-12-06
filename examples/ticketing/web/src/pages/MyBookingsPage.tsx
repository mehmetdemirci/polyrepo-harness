import { FormEvent, useCallback, useEffect, useState } from "react";
import { api } from "../api";
import { BookingTable } from "../components/BookingTable/BookingTable";
import { Button } from "../components/Button/Button";
import { Form } from "../components/Form/Form";
import { NotificationList } from "../components/NotificationList/NotificationList";
import { Text } from "../components/Text/Text";
import { TextField } from "../components/TextField/TextField";
import type { Overview } from "../types";

export function MyBookingsPage({ initialEmail }: { initialEmail: string }) {
  const [email, setEmail] = useState(initialEmail);
  const [overview, setOverview] = useState<Overview | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async (address: string) => {
    if (!address) return;
    setLoading(true);
    setError(null);
    try {
      setOverview(await api.overview(address));
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (initialEmail) void load(initialEmail);
  }, [initialEmail, load]);

  function submit(e: FormEvent) {
    e.preventDefault();
    void load(email);
  }

  return (
    <section>
      <h1>My bookings</h1>
      <Form inline onSubmit={submit} data-testid="overview-form">
        <TextField
          type="email"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="you@example.com"
          data-testid="overview-email-input"
        />
        <Button type="submit" disabled={loading} data-testid="load-overview">
          {loading ? "Loading…" : "Show"}
        </Button>
      </Form>
      {error && <Text tone="error" data-testid="overview-error">{error}</Text>}

      {overview && (
        <>
          {overview.degraded && (
            <Text tone="warning" data-testid="overview-degraded">
              Some data is temporarily unavailable; showing partial results.
            </Text>
          )}
          <h2>Bookings</h2>
          {overview.bookings.length === 0 ? (
            <Text tone="muted" data-testid="no-bookings">No bookings for {overview.email}.</Text>
          ) : (
            <BookingTable bookings={overview.bookings} />
          )}

          <h2>Notifications</h2>
          {overview.notifications.length === 0 ? (
            <Text tone="muted" data-testid="no-notifications">No notifications yet.</Text>
          ) : (
            <NotificationList notifications={overview.notifications} />
          )}
        </>
      )}
    </section>
  );
}
