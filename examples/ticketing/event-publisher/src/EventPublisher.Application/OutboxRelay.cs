using EventPublisher.Domain;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace EventPublisher.Application;

public sealed record BatchResult(int Fetched, int Published, bool Failed);

/// <summary>
/// Relays one batch of this replica's outbox documents (priority DESC, createdAt ASC). Stops at
/// the first failure so a later event of the same key never overtakes an earlier one; the failed
/// document is retried first on the next tick. A document is deleted only after RabbitMQ
/// confirmed it (ack), so delivery is at-least-once: a crash between confirm and delete
/// republishes the message, and consumers de-duplicate by eventId.
/// </summary>
public sealed class OutboxRelay(
    IOutboxStore store,
    IMessagePublisher publisher,
    ReplicaContext replica,
    IOptions<RelayOptions> options,
    ILogger<OutboxRelay> logger)
{
    public async Task<BatchResult> ProcessBatchAsync(CancellationToken ct)
    {
        var batch = await store.FetchBatchAsync(replica, options.Value.BatchSize, ct);
        var published = 0;

        foreach (var record in batch)
        {
            try
            {
                var message = OutboxMessageMapper.ToAmqpMessage(record);
                await publisher.PublishAsync(message, ct); // returns only after a broker ack
                await store.DeleteAsync(record.Id, ct);
                published++;
                logger.LogInformation("Published {Type} {EventId} partition={Partition} replica={ReplicaIndex}",
                    record.Type, record.EventId, record.Partition, replica.Index);
            }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                logger.LogWarning(ex, "Publishing {EventId} (partition {Partition}) failed; stopping batch to preserve order",
                    record.EventId, record.Partition);
                return new BatchResult(batch.Count, published, Failed: true);
            }
        }

        return new BatchResult(batch.Count, published, Failed: false);
    }
}
