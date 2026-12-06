using System.Text;
using EventPublisher.Domain;

namespace EventPublisher.Application;

/// <summary>A broker-agnostic description of the AMQP message to publish.</summary>
public sealed record AmqpMessage(
    string RoutingKey,
    string MessageId,
    string Type,
    string ContentType,
    DateTimeOffset Timestamp,
    IReadOnlyDictionary<string, object> Headers,
    byte[] Body);

public static class OutboxMessageMapper
{
    public const string EventTypeHeader = "x-event-type";
    public const string PartitionHeader = "x-partition";

    /// <summary>
    /// Routing key = type, message-id = eventId (consumers de-duplicate on it), body = payload as
    /// JSON. The payload only contains strings/integers, so its JSON is plain JSON.
    /// </summary>
    public static AmqpMessage ToAmqpMessage(OutboxRecord record)
    {
        if (string.IsNullOrWhiteSpace(record.EventId)) throw new InvalidOperationException($"Outbox {record.Id} has no eventId.");
        if (string.IsNullOrWhiteSpace(record.Type)) throw new InvalidOperationException($"Outbox {record.Id} has no type.");

        return new AmqpMessage(
            RoutingKey: record.Type,
            MessageId: record.EventId,
            Type: record.Type,
            ContentType: "application/json",
            Timestamp: new DateTimeOffset(DateTime.SpecifyKind(record.CreatedAt, DateTimeKind.Utc)),
            Headers: new Dictionary<string, object>
            {
                [EventTypeHeader] = record.Type,
                [PartitionHeader] = record.Partition,
            },
            Body: Encoding.UTF8.GetBytes(record.PayloadJson));
    }
}
