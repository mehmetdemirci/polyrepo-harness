using System.Text;
using Microsoft.Extensions.Logging.Abstractions;
using NotificationService.Application;
using NotificationService.Domain;

namespace NotificationService.Tests;

public class BookingCreatedHandlerTests
{
    private const string ValidPayload =
        """{"bookingId":"b-1","eventId":"evt-neon-garden","email":"alice@example.com","quantity":2,"bookedAt":"2026-03-14T18:30:00.123Z"}""";

    private readonly FakeNotificationRepository _store = new();
    private readonly BookingCreatedHandler _handler;

    public BookingCreatedHandlerTests()
    {
        _handler = new BookingCreatedHandler(_store, TimeProvider.System, NullLogger<BookingCreatedHandler>.Instance);
    }

    private static ReadOnlyMemory<byte> Bytes(string s) => Encoding.UTF8.GetBytes(s);

    [Fact]
    public async Task Valid_message_creates_notification()
    {
        var outcome = await _handler.HandleAsync("msg-1", Bytes(ValidPayload), default);

        Assert.Equal(HandleOutcome.Processed, outcome);
        var n = Assert.Single(_store.Items);
        Assert.Equal("msg-1", n.EventId);
        Assert.Equal("b-1", n.BookingId);
        Assert.Equal("alice@example.com", n.Email);
        Assert.Contains("2 ticket(s)", n.Message);
        Assert.Contains("evt-neon-garden", n.Message);
    }

    [Fact]
    public async Task Same_message_twice_is_idempotent()
    {
        Assert.Equal(HandleOutcome.Processed, await _handler.HandleAsync("msg-1", Bytes(ValidPayload), default));
        Assert.Equal(HandleOutcome.Duplicate, await _handler.HandleAsync("msg-1", Bytes(ValidPayload), default));

        Assert.Single(_store.Items);
    }

    [Fact]
    public async Task Different_messages_for_same_booking_payload_are_distinct()
    {
        await _handler.HandleAsync("msg-1", Bytes(ValidPayload), default);
        await _handler.HandleAsync("msg-2", Bytes(ValidPayload), default);
        Assert.Equal(2, _store.Items.Count);
    }

    [Theory]
    [InlineData("not json at all")]
    [InlineData("{\"bookingId\": ")]
    [InlineData("null")]
    [InlineData("""{"bookingId":"b-1","eventId":"evt-1","email":"a@example.com","quantity":"two","bookedAt":"x"}""")]
    [InlineData("""{"bookingId":"","eventId":"evt-1","email":"a@example.com","quantity":1,"bookedAt":"x"}""")]
    [InlineData("""{"bookingId":"b-1","eventId":"evt-1","email":"","quantity":1,"bookedAt":"x"}""")]
    [InlineData("""{"bookingId":"b-1","eventId":"evt-1","email":"a@example.com","quantity":0,"bookedAt":"x"}""")]
    public async Task Bad_payload_is_rejected_and_not_stored(string body)
    {
        var outcome = await _handler.HandleAsync("msg-1", Bytes(body), default);

        Assert.Equal(HandleOutcome.Rejected, outcome);
        Assert.Empty(_store.Items);
    }

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    public async Task Missing_message_id_is_rejected(string? messageId)
    {
        Assert.Equal(HandleOutcome.Rejected, await _handler.HandleAsync(messageId, Bytes(ValidPayload), default));
        Assert.Empty(_store.Items);
    }

    private sealed class FakeNotificationRepository : INotificationRepository
    {
        public List<Notification> Items { get; } = new();

        public Task<bool> TryInsertAsync(Notification notification, CancellationToken ct)
        {
            if (Items.Any(i => i.EventId == notification.EventId)) return Task.FromResult(false); // unique index
            Items.Add(notification);
            return Task.FromResult(true);
        }

        public Task<IReadOnlyList<Notification>> ListByEmailAsync(string email, CancellationToken ct) =>
            Task.FromResult<IReadOnlyList<Notification>>(Items.Where(i => i.Email == email).ToList());
    }
}
