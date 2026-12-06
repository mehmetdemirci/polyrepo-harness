using BookingApi.Application.Outbox;
using BookingApi.Domain;

namespace BookingApi.Application.Abstractions;

public enum ReserveSeatsResult
{
    Reserved,
    EventNotFound,
    InsufficientSeats,
}

public interface IEventRepository
{
    Task<IReadOnlyList<Event>> ListAsync(CancellationToken ct);
    Task<Event?> GetAsync(string id, CancellationToken ct);

    /// <summary>Atomically decrements availableSeats by <paramref name="quantity"/> if enough are left.</summary>
    Task<ReserveSeatsResult> TryReserveSeatsAsync(string id, int quantity, CancellationToken ct);
}

public interface IBookingRepository
{
    Task InsertAsync(Booking booking, CancellationToken ct);
    Task<IReadOnlyList<Booking>> ListByEmailAsync(string email, CancellationToken ct);
}

/// <summary>Writes integration events to the outbox collection.</summary>
public interface IOutboxWriter
{
    Task AddAsync(OutboxMessage message, CancellationToken ct);
}

/// <summary>
/// Runs <paramref name="work"/> in one database transaction. Repository calls made inside
/// <paramref name="work"/> join the transaction; an exception aborts it.
/// </summary>
public interface ITransactionRunner
{
    Task ExecuteAsync(Func<CancellationToken, Task> work, CancellationToken ct);
}

public interface IIdGenerator
{
    string NewId();
}
