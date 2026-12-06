using EventPublisher.Domain;

namespace EventPublisher.Application;

/// <summary>The outbox collection, seen from the relay. Published documents are deleted, so stored means pending.</summary>
public interface IOutboxStore
{
    /// <summary>Prepares the store (for example creates the read index). Idempotent.</summary>
    Task InitializeAsync(CancellationToken ct);

    /// <summary>The replica's next batch, in <see cref="OutboxOrdering"/> order.</summary>
    Task<IReadOnlyList<OutboxRecord>> FetchBatchAsync(ReplicaContext replica, int batchSize, CancellationToken ct);
    Task DeleteAsync(string id, CancellationToken ct);
    Task<long> CountPendingAsync(ReplicaContext replica, CancellationToken ct);
}

public interface IMessagePublisher
{
    /// <summary>Publishes and waits for the broker's publisher confirm. Throws on nack/timeout.</summary>
    Task PublishAsync(AmqpMessage message, CancellationToken ct);
}
