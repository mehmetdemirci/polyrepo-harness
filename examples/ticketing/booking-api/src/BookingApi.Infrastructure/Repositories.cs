using System.Text.Json;
using BookingApi.Application.Abstractions;
using BookingApi.Application.Outbox;
using BookingApi.Domain;
using MongoDB.Bson;
using MongoDB.Driver;

namespace BookingApi.Infrastructure;

public sealed class EventRepository(IMongoDatabase db, MongoSessionAccessor session) : IEventRepository
{
    private readonly IMongoCollection<EventDocument> _events = db.GetCollection<EventDocument>(Collections.Events);

    public async Task<IReadOnlyList<Event>> ListAsync(CancellationToken ct)
    {
        var docs = await _events.Find(FilterDefinition<EventDocument>.Empty)
            .SortBy(e => e.StartsAt).ToListAsync(ct);
        return docs.Select(d => d.ToDomain()).ToList();
    }

    public async Task<Event?> GetAsync(string id, CancellationToken ct)
    {
        var find = session.Current is { } s ? _events.Find(s, e => e.Id == id) : _events.Find(e => e.Id == id);
        var doc = await find.FirstOrDefaultAsync(ct);
        return doc?.ToDomain();
    }

    public async Task<ReserveSeatsResult> TryReserveSeatsAsync(string id, int quantity, CancellationToken ct)
    {
        // Conditional decrement: only matches when enough seats are left.
        var filter = Builders<EventDocument>.Filter.Eq(e => e.Id, id)
                   & Builders<EventDocument>.Filter.Gte(e => e.AvailableSeats, quantity);
        var update = Builders<EventDocument>.Update.Inc(e => e.AvailableSeats, -quantity);

        var result = session.Current is { } s
            ? await _events.UpdateOneAsync(s, filter, update, cancellationToken: ct)
            : await _events.UpdateOneAsync(filter, update, cancellationToken: ct);

        if (result.MatchedCount == 1) return ReserveSeatsResult.Reserved;
        return await GetAsync(id, ct) is null ? ReserveSeatsResult.EventNotFound : ReserveSeatsResult.InsufficientSeats;
    }
}

public sealed class BookingRepository(IMongoDatabase db, MongoSessionAccessor session) : IBookingRepository
{
    private readonly IMongoCollection<BookingDocument> _bookings = db.GetCollection<BookingDocument>(Collections.Bookings);

    public Task InsertAsync(Booking booking, CancellationToken ct) =>
        session.Current is { } s
            ? _bookings.InsertOneAsync(s, BookingDocument.From(booking), cancellationToken: ct)
            : _bookings.InsertOneAsync(BookingDocument.From(booking), cancellationToken: ct);

    public async Task<IReadOnlyList<Booking>> ListByEmailAsync(string email, CancellationToken ct)
    {
        var docs = await _bookings.Find(b => b.Email == email).SortByDescending(b => b.BookedAt).ToListAsync(ct);
        return docs.Select(d => d.ToDomain()).ToList();
    }
}

/// <summary>Writes outbox documents; the payload is stored as camelCase JSON converted to BSON.</summary>
public sealed class MongoOutboxWriter(IMongoDatabase db, MongoSessionAccessor session) : IOutboxWriter
{
    private static readonly JsonSerializerOptions PayloadJson = new(JsonSerializerDefaults.Web);
    private readonly IMongoCollection<OutboxDocument> _outbox = db.GetCollection<OutboxDocument>(Collections.Outbox);

    public Task AddAsync(OutboxMessage message, CancellationToken ct)
    {
        var doc = new OutboxDocument
        {
            Id = ObjectId.GenerateNewId(),
            EventId = message.EventId,
            Type = message.Type,
            PartitionKey = message.PartitionKey,
            Partition = message.Partition,
            Priority = message.Priority,
            Payload = BsonDocument.Parse(JsonSerializer.Serialize(message.Payload, message.Payload.GetType(), PayloadJson)),
            CreatedAt = message.CreatedAt,
        };
        return session.Current is { } s
            ? _outbox.InsertOneAsync(s, doc, cancellationToken: ct)
            : _outbox.InsertOneAsync(doc, cancellationToken: ct);
    }
}
