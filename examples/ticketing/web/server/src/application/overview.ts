/** Response of GET /api/me/overview. */
export interface Overview {
  email: string;
  bookings: unknown[];
  notifications: unknown[];
  degraded: boolean;
  errors?: Record<string, string>;
}

/** Where the overview's two lists come from (the API gateway, see infrastructure/gatewayClient). */
export interface OverviewSources {
  listBookings(email: string, requestId: string): Promise<unknown[]>;
  listNotifications(email: string, requestId: string): Promise<unknown[]>;
}

export interface OverviewResult {
  overview: Overview;
  /** True when neither list could be loaded. */
  allFailed: boolean;
}

/** Emails are matched lower-case and trimmed; an empty result means "no email". */
export const normalizeEmail = (raw: string): string => raw.trim().toLowerCase();

/**
 * Loads bookings and notifications in parallel. If one side fails the overview still has the
 * other list, with the failed one empty, degraded=true and errors.{bookings|notifications}.
 */
export async function getOverview(sources: OverviewSources, email: string, requestId: string): Promise<OverviewResult> {
  const [bookings, notifications] = await Promise.allSettled([
    sources.listBookings(email, requestId),
    sources.listNotifications(email, requestId),
  ]);

  const overview: Overview = {
    email,
    bookings: bookings.status === "fulfilled" ? bookings.value : [],
    notifications: notifications.status === "fulfilled" ? notifications.value : [],
    degraded: false,
  };
  const errors: Record<string, string> = {};
  if (bookings.status === "rejected") errors.bookings = errorMessage(bookings.reason);
  if (notifications.status === "rejected") errors.notifications = errorMessage(notifications.reason);
  if (Object.keys(errors).length > 0) {
    overview.degraded = true;
    overview.errors = errors;
  }

  const allFailed = bookings.status === "rejected" && notifications.status === "rejected";
  return { overview, allFailed };
}

const errorMessage = (err: unknown) => (err instanceof Error ? err.message : String(err));
