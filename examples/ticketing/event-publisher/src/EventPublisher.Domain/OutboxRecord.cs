namespace EventPublisher.Domain;

/// <summary>A pending outbox document, independent of how it is stored.</summary>
/// <param name="Id">Document id (the outbox <c>_id</c>, as a string).</param>
/// <param name="EventId">Message id (UUID); becomes the AMQP message-id.</param>
/// <param name="Type">Event type, e.g. <c>booking.created</c>.</param>
/// <param name="Partition">Outbox partition assigned by the writer.</param>
/// <param name="Priority">Higher is relayed first.</param>
/// <param name="PayloadJson">The <c>payload</c> as JSON text; published as the message body.</param>
/// <param name="CreatedAt">UTC creation time.</param>
public sealed record OutboxRecord(
    string Id,
    string EventId,
    string Type,
    int Partition,
    int Priority,
    string PayloadJson,
    DateTime CreatedAt);

/// <summary>
/// Which pending documents a replica relays, and in which order: documents whose
/// <c>partition % ReplicaCount == ReplicaIndex</c>, ordered by <c>priority</c> DESC, then
/// <c>createdAt</c> ASC (then id as a tie-breaker), limited to the batch size.
/// The MongoDB store expresses the same rules as a query (Infrastructure <c>OutboxQuery</c>).
/// </summary>
public static class OutboxOrdering
{
    /// <summary>The rules applied in memory (used by tests and fakes; documents the semantics).</summary>
    public static IReadOnlyList<OutboxRecord> Apply(IEnumerable<OutboxRecord> pending, ReplicaContext replica, int batchSize) =>
        pending.Where(r => ReplicaAssignment.Owns(r.Partition, replica))
            .OrderByDescending(r => r.Priority)
            .ThenBy(r => r.CreatedAt)
            .ThenBy(r => r.Id, StringComparer.Ordinal)
            .Take(batchSize)
            .ToList();
}
