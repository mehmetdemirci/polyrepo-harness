namespace BookingApi.Application.Outbox;

/// <summary>
/// A message written to the transactional outbox in the same transaction as the business change.
/// </summary>
/// <param name="EventId">Unique message id (UUID). Becomes the AMQP message-id; consumers de-duplicate on it.</param>
/// <param name="Type">Event type, e.g. <c>booking.created</c>.</param>
/// <param name="PartitionKey">Aggregate id used for ordering (the concert's event id).</param>
/// <param name="Partition">Outbox partition derived from <paramref name="PartitionKey"/>.</param>
/// <param name="Priority">Higher is relayed first within a replica's batch (default 0).</param>
/// <param name="Payload">Event payload; serialized as camelCase JSON.</param>
/// <param name="CreatedAt">UTC creation time.</param>
public sealed record OutboxMessage(
    string EventId,
    string Type,
    string PartitionKey,
    int Partition,
    int Priority,
    object Payload,
    DateTime CreatedAt);

/// <summary>
/// Relay priority per event type, stored in the outbox document's <c>priority</c> field.
/// Higher values are meant to be relayed first. Use a higher value for urgent types.
/// </summary>
public static class OutboxPriorities
{
    public const int Default = 0;

    private static readonly Dictionary<string, int> ByType = new()
    {
        [Contracts.EventTypes.BookingCreated] = Default,
    };

    public static int For(string eventType) => ByType.TryGetValue(eventType, out var p) ? p : Default;
}
