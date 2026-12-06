namespace BookingApi.Application.Contracts;

/// <summary>
/// Payload of the <c>booking.created</c> integration event.
/// <para>
/// Serialized as camelCase JSON (bookingId, eventId, email, quantity, bookedAt) into the outbox
/// document's <c>payload</c>. The JSON field names are part of the published event contract.
/// </para>
/// </summary>
/// <param name="BookingId">Id of the booking.</param>
/// <param name="EventId">Id of the concert/event that was booked (NOT the message id).</param>
/// <param name="Email">Email the booking was made with.</param>
/// <param name="Quantity">Number of tickets.</param>
/// <param name="BookedAt">RFC 3339 UTC timestamp with millisecond precision.</param>
public sealed record BookingCreated(
    string BookingId,
    string EventId,
    string Email,
    int Quantity,
    string BookedAt);

public static class EventTypes
{
    /// <summary>Event type; also the AMQP routing key on the <c>ticketing.events</c> exchange.</summary>
    public const string BookingCreated = "booking.created";
}
