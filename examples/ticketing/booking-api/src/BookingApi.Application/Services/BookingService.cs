using System.Globalization;
using System.Net.Mail;
using BookingApi.Application.Abstractions;
using BookingApi.Application.Contracts;
using BookingApi.Application.Outbox;
using BookingApi.Application.Partitioning;
using BookingApi.Domain;

namespace BookingApi.Application.Services;

public sealed record CreateBookingRequest(string? EventId, string? Email, int Quantity);

/// <summary>Booking use cases. Depends only on ports, so it is unit-testable without MongoDB.</summary>
public sealed class BookingService(
    IEventRepository events,
    IBookingRepository bookings,
    IOutboxWriter outbox,
    ITransactionRunner transactions,
    IIdGenerator ids,
    TimeProvider clock,
    IPartitioner<BookingCreated> partitioner)
{
    public const int MaxTicketsPerBooking = 10;
    public const string BookedAtFormat = "yyyy-MM-dd'T'HH:mm:ss.fff'Z'";

    public Task<IReadOnlyList<Event>> ListEventsAsync(CancellationToken ct) => events.ListAsync(ct);

    public async Task<Event> GetEventAsync(string id, CancellationToken ct) =>
        await events.GetAsync(id, ct) ?? throw new EventNotFoundException(id);

    public Task<IReadOnlyList<Booking>> ListBookingsAsync(string? email, CancellationToken ct)
    {
        var normalized = Normalize(email);
        if (normalized.Length == 0) throw new BookingValidationException("email", "is required");
        return bookings.ListByEmailAsync(normalized, ct);
    }

    /// <summary>
    /// Reserves seats, stores the booking and writes a <c>booking.created</c> outbox message,
    /// all in one MongoDB transaction (transactional outbox pattern).
    /// </summary>
    public async Task<Booking> CreateBookingAsync(CreateBookingRequest request, CancellationToken ct)
    {
        var eventId = (request.EventId ?? "").Trim();
        var email = Normalize(request.Email);
        Validate(eventId, email, request.Quantity);

        var bookedAt = TruncateToMilliseconds(clock.GetUtcNow().UtcDateTime);
        var booking = new Booking(ids.NewId(), eventId, email, request.Quantity, Booking.StatusConfirmed, bookedAt);

        var payload = new BookingCreated(
            BookingId: booking.Id,
            EventId: booking.EventId,
            Email: booking.Email,
            Quantity: booking.Quantity,
            BookedAt: bookedAt.ToString(BookedAtFormat, CultureInfo.InvariantCulture));

        // Partition key = the aggregate (concert) id, so all bookings of one concert land in the
        // same partition and can be relayed in order.
        var message = new OutboxMessage(
            EventId: ids.NewId(),
            Type: EventTypes.BookingCreated,
            PartitionKey: booking.EventId,
            Partition: partitioner.GetPartition(payload),
            Priority: OutboxPriorities.For(EventTypes.BookingCreated),
            Payload: payload,
            CreatedAt: bookedAt);

        await transactions.ExecuteAsync(async txCt =>
        {
            var result = await events.TryReserveSeatsAsync(eventId, request.Quantity, txCt);
            switch (result)
            {
                case ReserveSeatsResult.EventNotFound: throw new EventNotFoundException(eventId);
                case ReserveSeatsResult.InsufficientSeats: throw new InsufficientSeatsException(eventId, request.Quantity);
            }
            await bookings.InsertAsync(booking, txCt);
            await outbox.AddAsync(message, txCt);
        }, ct);

        return booking;
    }

    private static void Validate(string eventId, string email, int quantity)
    {
        if (eventId.Length == 0) throw new BookingValidationException("eventId", "is required");
        if (email.Length == 0) throw new BookingValidationException("email", "is required");
        if (!MailAddress.TryCreate(email, out var addr) || addr.Address != email || !email.Contains('.'))
            throw new BookingValidationException("email", "is not a valid email address");
        if (quantity is < 1 or > MaxTicketsPerBooking)
            throw new BookingValidationException("quantity", $"must be between 1 and {MaxTicketsPerBooking}");
    }

    private static string Normalize(string? email) => (email ?? "").Trim().ToLowerInvariant();

    private static DateTime TruncateToMilliseconds(DateTime t) =>
        new(t.Ticks - t.Ticks % TimeSpan.TicksPerMillisecond, DateTimeKind.Utc);
}
