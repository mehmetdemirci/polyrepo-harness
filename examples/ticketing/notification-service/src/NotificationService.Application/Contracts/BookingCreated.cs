using System.Text.Json.Serialization;

namespace NotificationService.Application.Contracts;

/// <summary>
/// Payload of the <c>booking.created</c> event received from the <c>ticketing.events</c> exchange.
/// The JSON field names are the event's wire format.
/// </summary>
public sealed record BookingCreated(
    [property: JsonPropertyName("bookingId")] string BookingId,
    [property: JsonPropertyName("eventId")] string EventId,   // the concert/event id, not the message id
    [property: JsonPropertyName("email")] string Email,
    [property: JsonPropertyName("quantity")] int Quantity,
    [property: JsonPropertyName("bookedAt")] string BookedAt);
