// Response shapes of the /api endpoints used by the app.

export interface TicketEvent {
  id: string;
  name: string;
  venue: string;
  startsAt: string;
  capacity: number;
  availableSeats: number;
  priceCents: number;
}

export interface Booking {
  id: string;
  eventId: string;
  email: string;
  quantity: number;
  status: string;
  bookedAt: string;
}

export interface Notification {
  eventId: string; // message id of the booking.created event
  bookingId: string;
  email: string;
  message: string;
  createdAt: string;
}

export interface Overview {
  email: string;
  bookings: Booking[];
  notifications: Notification[];
  degraded: boolean;
  errors?: Record<string, string>;
}
