namespace BookingApi.Domain;

/// <summary>A confirmed reservation of <see cref="Quantity"/> seats for one event.</summary>
public sealed record Booking(
    string Id,
    string EventId,
    string Email,
    int Quantity,
    string Status,
    DateTime BookedAt)
{
    public const string StatusConfirmed = "confirmed";
}
