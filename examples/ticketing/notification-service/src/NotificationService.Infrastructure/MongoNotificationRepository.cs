using MongoDB.Bson;
using MongoDB.Bson.Serialization.Attributes;
using MongoDB.Driver;
using NotificationService.Application;
using NotificationService.Domain;

namespace NotificationService.Infrastructure;

internal sealed class NotificationDocument
{
    [BsonId] public ObjectId Id { get; set; }
    [BsonElement("eventId")] public string EventId { get; set; } = "";
    [BsonElement("bookingId")] public string BookingId { get; set; } = "";
    [BsonElement("email")] public string Email { get; set; } = "";
    [BsonElement("message")] public string Message { get; set; } = "";
    [BsonElement("createdAt")] public DateTime CreatedAt { get; set; }
}

public sealed class MongoNotificationRepository(IMongoDatabase db) : INotificationRepository
{
    public const string CollectionName = "notifications";
    private readonly IMongoCollection<NotificationDocument> _notifications = db.GetCollection<NotificationDocument>(CollectionName);

    public async Task EnsureIndexesAsync(CancellationToken ct)
    {
        await _notifications.Indexes.CreateManyAsync(new[]
        {
            // Idempotency: one notification per message, however often it is redelivered.
            new CreateIndexModel<NotificationDocument>(Builders<NotificationDocument>.IndexKeys.Ascending(n => n.EventId),
                new CreateIndexOptions { Unique = true }),
            new CreateIndexModel<NotificationDocument>(Builders<NotificationDocument>.IndexKeys
                .Ascending(n => n.Email).Descending(n => n.CreatedAt)),
        }, ct);
    }

    public async Task<bool> TryInsertAsync(Notification n, CancellationToken ct)
    {
        try
        {
            await _notifications.InsertOneAsync(new NotificationDocument
            {
                Id = ObjectId.GenerateNewId(),
                EventId = n.EventId, BookingId = n.BookingId, Email = n.Email,
                Message = n.Message, CreatedAt = n.CreatedAt,
            }, cancellationToken: ct);
            return true;
        }
        catch (MongoWriteException ex) when (ex.WriteError?.Category == ServerErrorCategory.DuplicateKey)
        {
            return false;
        }
    }

    public async Task<IReadOnlyList<Notification>> ListByEmailAsync(string email, CancellationToken ct)
    {
        var docs = await _notifications.Find(n => n.Email == email).SortByDescending(n => n.CreatedAt).ToListAsync(ct);
        return docs.Select(d => new Notification(d.EventId, d.BookingId, d.Email, d.Message, d.CreatedAt)).ToList();
    }
}
