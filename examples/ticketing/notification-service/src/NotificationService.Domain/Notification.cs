namespace NotificationService.Domain;

/// <param name="EventId">The message id (outbox eventId / AMQP message-id) — the idempotency key.</param>
public sealed record Notification(string EventId, string BookingId, string Email, string Message, DateTime CreatedAt)
{
    /// <summary>The confirmation sent for a booking.</summary>
    /// <param name="messageId">Id of the message that announced the booking; one notification per message.</param>
    /// <param name="concertId">The booked concert/event id.</param>
    public static Notification BookingConfirmed(
        string messageId, string bookingId, string email, int quantity, string concertId, DateTime createdAt) =>
        new(
            EventId: messageId,
            BookingId: bookingId,
            Email: email,
            Message: $"Your booking {bookingId} for {quantity} ticket(s) to {concertId} is confirmed.",
            CreatedAt: createdAt);
}
