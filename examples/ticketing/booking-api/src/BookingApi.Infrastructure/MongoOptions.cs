namespace BookingApi.Infrastructure;

public sealed class MongoOptions
{
    public const string SectionName = "Mongo";

    /// <summary>Must point to a replica set: multi-document transactions require one.</summary>
    public string ConnectionString { get; set; } = "mongodb://localhost:27017/?directConnection=true";
    public string Database { get; set; } = "ticketing";
}

/// <summary>Collection names.</summary>
public static class Collections
{
    public const string Events = "events";
    public const string Bookings = "bookings";
    public const string Outbox = "outbox";
}
