namespace BookingApi.Domain;

/// <summary>Invalid input (mapped to HTTP 400).</summary>
public sealed class BookingValidationException(string field, string message)
    : Exception($"{field}: {message}")
{
    public string Field { get; } = field;
    public string Reason { get; } = message;
}

/// <summary>The referenced event does not exist (mapped to HTTP 404).</summary>
public sealed class EventNotFoundException(string eventId)
    : Exception($"Event '{eventId}' was not found.")
{
    public string EventId { get; } = eventId;
}

/// <summary>Fewer seats are left than requested (mapped to HTTP 409).</summary>
public sealed class InsufficientSeatsException(string eventId, int requested)
    : Exception($"Not enough seats available for event '{eventId}' (requested {requested}).")
{
    public string EventId { get; } = eventId;
    public int Requested { get; } = requested;
}
