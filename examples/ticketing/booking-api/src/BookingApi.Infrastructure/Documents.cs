using BookingApi.Domain;
using MongoDB.Bson.Serialization.Attributes;
using MongoDB.Bson;

namespace BookingApi.Infrastructure;

internal sealed class EventDocument
{
    [BsonId] public string Id { get; set; } = "";
    [BsonElement("name")] public string Name { get; set; } = "";
    [BsonElement("venue")] public string Venue { get; set; } = "";
    [BsonElement("startsAt")] public DateTime StartsAt { get; set; }
    [BsonElement("capacity")] public int Capacity { get; set; }
    [BsonElement("availableSeats")] public int AvailableSeats { get; set; }
    [BsonElement("priceCents")] public int PriceCents { get; set; }

    public Event ToDomain() => new(Id, Name, Venue, StartsAt, Capacity, AvailableSeats, PriceCents);
}

internal sealed class BookingDocument
{
    [BsonId] public string Id { get; set; } = "";
    [BsonElement("eventId")] public string EventId { get; set; } = "";
    [BsonElement("email")] public string Email { get; set; } = "";
    [BsonElement("quantity")] public int Quantity { get; set; }
    [BsonElement("status")] public string Status { get; set; } = "";
    [BsonElement("bookedAt")] public DateTime BookedAt { get; set; }

    public Booking ToDomain() => new(Id, EventId, Email, Quantity, Status, BookedAt);

    public static BookingDocument From(Booking b) => new()
    {
        Id = b.Id, EventId = b.EventId, Email = b.Email,
        Quantity = b.Quantity, Status = b.Status, BookedAt = b.BookedAt,
    };
}

/// <summary>
/// Shape of an outbox document:
/// { _id, eventId, type, partitionKey, partition, priority, payload, createdAt }.
/// The field names are part of the outbox contract; documents are removed once relayed.
/// </summary>
internal sealed class OutboxDocument
{
    [BsonId] public ObjectId Id { get; set; }
    [BsonElement("eventId")] public string EventId { get; set; } = "";
    [BsonElement("type")] public string Type { get; set; } = "";
    [BsonElement("partitionKey")] public string PartitionKey { get; set; } = "";
    [BsonElement("partition")] public int Partition { get; set; }
    [BsonElement("priority")] public int Priority { get; set; }
    [BsonElement("payload")] public BsonDocument Payload { get; set; } = new();
    [BsonElement("createdAt")] public DateTime CreatedAt { get; set; }
}
