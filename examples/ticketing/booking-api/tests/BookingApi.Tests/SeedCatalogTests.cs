using BookingApi.Infrastructure;
using Xunit;

namespace BookingApi.Tests;

public class SeedCatalogTests
{
    [Fact]
    public void Seed_catalog_is_embedded_and_consistent()
    {
        var events = SeedCatalog.Load();

        Assert.Equal(events.Count, events.Select(e => e.Id).Distinct().Count());
        Assert.All(events, e => Assert.InRange(e.AvailableSeats, 0, e.Capacity));
        Assert.All(events, e => Assert.True(e.DaysFromNow > 0, $"{e.Id} must be in the future"));
        // The e2e suites book from these: one event with room for a booking, one nearly sold out.
        Assert.Contains(events, e => e.AvailableSeats >= 10);
        Assert.Contains(events, e => e.AvailableSeats is > 0 and < 10);
    }
}
