using BookingApi.Application.Abstractions;
using BookingApi.Application.Outbox;
using BookingApi.Domain;

namespace BookingApi.Tests;

internal sealed class FakeEventRepository : IEventRepository
{
    public Dictionary<string, Event> Events { get; } = new();

    public Task<IReadOnlyList<Event>> ListAsync(CancellationToken ct) =>
        Task.FromResult<IReadOnlyList<Event>>(Events.Values.ToList());

    public Task<Event?> GetAsync(string id, CancellationToken ct) =>
        Task.FromResult(Events.TryGetValue(id, out var e) ? e : null);

    public Task<ReserveSeatsResult> TryReserveSeatsAsync(string id, int quantity, CancellationToken ct)
    {
        if (!Events.TryGetValue(id, out var e)) return Task.FromResult(ReserveSeatsResult.EventNotFound);
        if (e.AvailableSeats < quantity) return Task.FromResult(ReserveSeatsResult.InsufficientSeats);
        Events[id] = e with { AvailableSeats = e.AvailableSeats - quantity };
        return Task.FromResult(ReserveSeatsResult.Reserved);
    }
}

internal sealed class FakeBookingRepository : IBookingRepository
{
    public List<Booking> Items { get; } = new();

    public Task InsertAsync(Booking booking, CancellationToken ct)
    {
        Items.Add(booking);
        return Task.CompletedTask;
    }

    public Task<IReadOnlyList<Booking>> ListByEmailAsync(string email, CancellationToken ct) =>
        Task.FromResult<IReadOnlyList<Booking>>(Items.Where(b => b.Email == email).ToList());
}

internal sealed class FakeOutboxWriter : IOutboxWriter
{
    public List<OutboxMessage> Items { get; } = new();

    public Task AddAsync(OutboxMessage message, CancellationToken ct)
    {
        Items.Add(message);
        return Task.CompletedTask;
    }
}

internal sealed class FakeTransactionRunner : ITransactionRunner
{
    public int Calls { get; private set; }

    public Task ExecuteAsync(Func<CancellationToken, Task> work, CancellationToken ct)
    {
        Calls++;
        return work(ct);
    }
}

internal sealed class SequentialIds(params string[] ids) : IIdGenerator
{
    private readonly Queue<string> _ids = new(ids);
    public string NewId() => _ids.Dequeue();
}

internal sealed class FixedTime(DateTimeOffset now) : TimeProvider
{
    public override DateTimeOffset GetUtcNow() => now;
}
