using Microsoft.Extensions.Logging;
using MongoDB.Bson;
using MongoDB.Driver;

namespace BookingApi.Infrastructure;

/// <summary>Creates indexes and seeds demo events when the events collection is empty.</summary>
public sealed class DatabaseInitializer(IMongoDatabase db, ILogger<DatabaseInitializer> logger)
{
    public async Task InitializeAsync(CancellationToken ct)
    {
        await db.GetCollection<BsonDocument>(Collections.Bookings).Indexes.CreateOneAsync(
            new CreateIndexModel<BsonDocument>(Builders<BsonDocument>.IndexKeys.Ascending("email").Descending("bookedAt")),
            cancellationToken: ct);

        var outbox = db.GetCollection<BsonDocument>(Collections.Outbox);
        await outbox.Indexes.CreateManyAsync(new[]
        {
            // Supports relaying by partition, then priority DESC, createdAt ASC.
            new CreateIndexModel<BsonDocument>(Builders<BsonDocument>.IndexKeys
                .Ascending("partition").Descending("priority").Ascending("createdAt")),
            new CreateIndexModel<BsonDocument>(Builders<BsonDocument>.IndexKeys.Ascending("eventId"),
                new CreateIndexOptions { Unique = true }),
        }, ct);

        var events = db.GetCollection<EventDocument>(Collections.Events);
        if (await events.CountDocumentsAsync(FilterDefinition<EventDocument>.Empty, cancellationToken: ct) > 0) return;

        var baseDate = DateTime.UtcNow.Date.AddHours(20);
        var seed = SeedCatalog.Load()
            .Select(e => Seed(e.Id, e.Name, e.Venue, baseDate.AddDays(e.DaysFromNow), e.Capacity, e.AvailableSeats, e.PriceCents))
            .ToArray();
        await events.InsertManyAsync(seed, cancellationToken: ct);
        logger.LogInformation("Seeded {Count} demo events", seed.Length);
    }

    private static EventDocument Seed(string id, string name, string venue, DateTime startsAt, int capacity, int available, int price) =>
        new() { Id = id, Name = name, Venue = venue, StartsAt = startsAt, Capacity = capacity, AvailableSeats = available, PriceCents = price };
}
