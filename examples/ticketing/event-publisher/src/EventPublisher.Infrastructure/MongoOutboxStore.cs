using EventPublisher.Application;
using EventPublisher.Domain;
using MongoDB.Bson;
using MongoDB.Bson.IO;
using MongoDB.Driver;

namespace EventPublisher.Infrastructure;

/// <summary>
/// The read query of one replica (<see cref="OutboxOrdering"/> as MongoDB documents): documents
/// whose <c>partition % ReplicaCount == ReplicaIndex</c>, ordered by <c>priority</c> DESC, then
/// <c>createdAt</c> ASC (then <c>_id</c> as a tie-breaker), limited to the batch size. Served by
/// the index {partition:1, priority:-1, createdAt:1}.
/// Published documents are deleted, so "in the collection" means "pending".
/// </summary>
public static class OutboxQuery
{
    public static BsonDocument Filter(ReplicaContext replica) =>
        new("partition", new BsonDocument("$mod", new BsonArray { replica.Count, replica.Index }));

    public static readonly BsonDocument Sort = new() { { "priority", -1 }, { "createdAt", 1 }, { "_id", 1 } };

    public static readonly BsonDocument IndexKeys = new() { { "partition", 1 }, { "priority", -1 }, { "createdAt", 1 } };
}

/// <summary>
/// The <c>outbox</c> collection:
/// { _id, eventId, type, partitionKey, partition, priority, payload, createdAt } (written by booking-api).
/// </summary>
public sealed class MongoOutboxStore(IMongoDatabase db) : IOutboxStore
{
    public const string CollectionName = "outbox";
    private static readonly JsonWriterSettings RelaxedJson = new() { OutputMode = JsonOutputMode.RelaxedExtendedJson };
    private readonly IMongoCollection<BsonDocument> _outbox = db.GetCollection<BsonDocument>(CollectionName);

    public Task InitializeAsync(CancellationToken ct) =>
        _outbox.Indexes.CreateOneAsync(new CreateIndexModel<BsonDocument>(OutboxQuery.IndexKeys), cancellationToken: ct);

    public async Task<IReadOnlyList<OutboxRecord>> FetchBatchAsync(ReplicaContext replica, int batchSize, CancellationToken ct)
    {
        var docs = await _outbox.Find(OutboxQuery.Filter(replica))
            .Sort(OutboxQuery.Sort)
            .Limit(batchSize)
            .ToListAsync(ct);

        return docs.Select(ToRecord).ToList();
    }

    public Task DeleteAsync(string id, CancellationToken ct) =>
        _outbox.DeleteOneAsync(new BsonDocument("_id", ObjectId.Parse(id)), ct);

    public Task<long> CountPendingAsync(ReplicaContext replica, CancellationToken ct) =>
        _outbox.CountDocumentsAsync(OutboxQuery.Filter(replica), cancellationToken: ct);

    /// <summary>
    /// Maps an outbox document. The payload only contains strings/integers, so relaxed extended
    /// JSON is plain JSON; it becomes the message body unchanged.
    /// </summary>
    public static OutboxRecord ToRecord(BsonDocument d) => new(
        Id: d["_id"].AsObjectId.ToString(),
        EventId: d.GetValue("eventId", "").AsString,
        Type: d.GetValue("type", "").AsString,
        Partition: d.GetValue("partition", 0).ToInt32(),
        Priority: d.GetValue("priority", 0).ToInt32(),
        PayloadJson: d.GetValue("payload", new BsonDocument()).AsBsonDocument.ToJson(RelaxedJson),
        CreatedAt: d["createdAt"].ToUniversalTime());
}
