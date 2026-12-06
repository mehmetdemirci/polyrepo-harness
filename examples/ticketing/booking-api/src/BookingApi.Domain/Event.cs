namespace BookingApi.Domain;

/// <summary>Something people can book tickets for (a concert, a talk, ...).</summary>
public sealed record Event(
    string Id,
    string Name,
    string Venue,
    DateTime StartsAt,
    int Capacity,
    int AvailableSeats,
    int PriceCents);
