using System.Text;
using System.Text.Json;
using EventPublisher.Application;
using EventPublisher.Domain;
using EventPublisher.Infrastructure;
using MongoDB.Bson;

namespace EventPublisher.Tests;

public class OutboxMessageMapperTests
{
    /// <summary>An outbox document as booking-api writes it, read through the MongoDB store's mapping.</summary>
    internal static OutboxRecord Record(string eventId = "6f1c2a8e-0000-4000-8000-000000000001", int partition = 17, int priority = 0) =>
        MongoOutboxStore.ToRecord(new BsonDocument
        {
            { "_id", ObjectId.GenerateNewId() },
            { "eventId", eventId },
            { "type", "booking.created" },
            { "partitionKey", "evt-neon-garden" },
            { "partition", partition },
            { "priority", priority },
            {
                "payload", new BsonDocument
                {
                    { "bookingId", "b-1" },
                    { "eventId", "evt-neon-garden" },
                    { "email", "alice@example.com" },
                    { "quantity", 2 },
                    { "bookedAt", "2026-03-14T18:30:00.123Z" },
                }
            },
            { "createdAt", new DateTime(2026, 3, 14, 18, 30, 0, 123, DateTimeKind.Utc) },
        });

    [Fact]
    public void Maps_routing_key_message_id_and_headers()
    {
        var msg = OutboxMessageMapper.ToAmqpMessage(Record());

        Assert.Equal("booking.created", msg.RoutingKey);
        Assert.Equal("booking.created", msg.Type);
        Assert.Equal("6f1c2a8e-0000-4000-8000-000000000001", msg.MessageId);
        Assert.Equal("application/json", msg.ContentType);
        Assert.Equal("booking.created", msg.Headers["x-event-type"]);
        Assert.Equal(17, msg.Headers["x-partition"]);
        Assert.Equal(new DateTimeOffset(2026, 3, 14, 18, 30, 0, 123, TimeSpan.Zero), msg.Timestamp);
    }

    [Fact]
    public void Body_is_plain_json_payload_with_contract_fields()
    {
        var msg = OutboxMessageMapper.ToAmqpMessage(Record());
        using var json = JsonDocument.Parse(Encoding.UTF8.GetString(msg.Body));
        var root = json.RootElement;

        Assert.Equal("b-1", root.GetProperty("bookingId").GetString());
        Assert.Equal("evt-neon-garden", root.GetProperty("eventId").GetString());
        Assert.Equal("alice@example.com", root.GetProperty("email").GetString());
        Assert.Equal(2, root.GetProperty("quantity").GetInt32());
        Assert.Equal("2026-03-14T18:30:00.123Z", root.GetProperty("bookedAt").GetString());
    }

    [Fact]
    public void Missing_event_id_is_rejected()
    {
        Assert.Throws<InvalidOperationException>(() => OutboxMessageMapper.ToAmqpMessage(Record(eventId: "")));
    }
}
