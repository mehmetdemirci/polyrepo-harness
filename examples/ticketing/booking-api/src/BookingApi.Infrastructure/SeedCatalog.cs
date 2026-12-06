using System.Text.Json;

namespace BookingApi.Infrastructure;

/// <summary>The demo events in <c>Seed/events.json</c>, embedded in the assembly.</summary>
public static class SeedCatalog
{
    public sealed record SeedEvent(
        string Id, string Name, string Venue, int DaysFromNow, int Capacity, int AvailableSeats, int PriceCents);

    public static IReadOnlyList<SeedEvent> Load()
    {
        using var stream = typeof(SeedCatalog).Assembly.GetManifestResourceStream("BookingApi.Infrastructure.Seed.events.json")
            ?? throw new InvalidOperationException("Seed/events.json is not embedded in the assembly");
        return JsonSerializer.Deserialize<List<SeedEvent>>(stream, new JsonSerializerOptions(JsonSerializerDefaults.Web))
            ?? throw new InvalidOperationException("Seed/events.json is empty");
    }
}
