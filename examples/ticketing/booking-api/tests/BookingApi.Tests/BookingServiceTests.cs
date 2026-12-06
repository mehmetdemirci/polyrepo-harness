using BookingApi.Application.Contracts;
using BookingApi.Application.Partitioning;
using BookingApi.Application.Services;
using BookingApi.Domain;

namespace BookingApi.Tests;

public class BookingServiceTests
{
    private readonly FakeEventRepository _events = new();
    private readonly FakeBookingRepository _bookings = new();
    private readonly FakeOutboxWriter _outbox = new();
    private readonly FakeTransactionRunner _tx = new();
    private readonly IPartitioner<BookingCreated> _partitioner =
        PartitionerBuilder.For<string>().WithPartitionCount(64).WithPartitionKey<BookingCreated>(e => e.EventId).Build();
    private readonly BookingService _service;

    public BookingServiceTests()
    {
        _events.Events["evt-1"] = new Event("evt-1", "Test Concert", "Hall", DateTime.UtcNow, 100, 5, 1000);
        _service = new BookingService(_events, _bookings, _outbox, _tx,
            new SequentialIds("booking-id-1", "message-id-1"),
            new FixedTime(new DateTimeOffset(2026, 3, 14, 18, 30, 0, 123, TimeSpan.Zero).AddTicks(4567)),
            _partitioner);
    }

    [Fact]
    public async Task Creates_booking_and_outbox_message_in_one_transaction()
    {
        var booking = await _service.CreateBookingAsync(new CreateBookingRequest("evt-1", "  Alice@Example.com ", 2), default);

        Assert.Equal(1, _tx.Calls);
        Assert.Equal(3, _events.Events["evt-1"].AvailableSeats);
        Assert.Equal("booking-id-1", booking.Id);
        Assert.Equal("alice@example.com", booking.Email);
        Assert.Equal(Booking.StatusConfirmed, booking.Status);
        Assert.Single(_bookings.Items);
        Assert.Single(_outbox.Items);
    }

    [Fact]
    public async Task Outbox_message_has_booking_created_contract()
    {
        await _service.CreateBookingAsync(new CreateBookingRequest("evt-1", "bob@example.com", 3), default);

        var msg = Assert.Single(_outbox.Items);
        Assert.Equal("booking.created", msg.Type);
        Assert.Equal("message-id-1", msg.EventId);
        Assert.Equal("evt-1", msg.PartitionKey);
        Assert.Equal(_partitioner.GetPartition((BookingCreated)msg.Payload), msg.Partition);
        Assert.InRange(msg.Partition, 0, 63);
        Assert.Equal(0, msg.Priority);
        Assert.Equal(new DateTime(2026, 3, 14, 18, 30, 0, 123, DateTimeKind.Utc), msg.CreatedAt);

        var payload = Assert.IsType<BookingCreated>(msg.Payload);
        Assert.Equal(new BookingCreated("booking-id-1", "evt-1", "bob@example.com", 3, "2026-03-14T18:30:00.123Z"), payload);
    }

    [Fact]
    public async Task Payload_serializes_with_contract_field_names()
    {
        await _service.CreateBookingAsync(new CreateBookingRequest("evt-1", "bob@example.com", 1), default);

        var json = System.Text.Json.JsonSerializer.Serialize(_outbox.Items[0].Payload,
            new System.Text.Json.JsonSerializerOptions(System.Text.Json.JsonSerializerDefaults.Web));
        Assert.Equal(
            """{"bookingId":"booking-id-1","eventId":"evt-1","email":"bob@example.com","quantity":1,"bookedAt":"2026-03-14T18:30:00.123Z"}""",
            json);
    }

    [Fact]
    public async Task Insufficient_seats_throws_and_writes_nothing()
    {
        var ex = await Assert.ThrowsAsync<InsufficientSeatsException>(() =>
            _service.CreateBookingAsync(new CreateBookingRequest("evt-1", "carol@example.com", 6), default));

        Assert.Equal("evt-1", ex.EventId);
        Assert.Equal(5, _events.Events["evt-1"].AvailableSeats);
        Assert.Empty(_bookings.Items);
        Assert.Empty(_outbox.Items);
    }

    [Fact]
    public async Task Unknown_event_throws_not_found()
    {
        await Assert.ThrowsAsync<EventNotFoundException>(() =>
            _service.CreateBookingAsync(new CreateBookingRequest("nope", "dan@example.com", 1), default));
    }

    [Theory]
    [InlineData("evt-1", "a@example.com", 0, "quantity")]
    [InlineData("evt-1", "a@example.com", -2, "quantity")]
    [InlineData("evt-1", "a@example.com", 11, "quantity")]
    [InlineData("evt-1", "", 1, "email")]
    [InlineData("evt-1", "not-an-email", 1, "email")]
    [InlineData("", "a@example.com", 1, "eventId")]
    public async Task Invalid_input_is_rejected_before_any_transaction(string eventId, string email, int quantity, string field)
    {
        var ex = await Assert.ThrowsAsync<BookingValidationException>(() =>
            _service.CreateBookingAsync(new CreateBookingRequest(eventId, email, quantity), default));

        Assert.Equal(field, ex.Field);
        Assert.Equal(0, _tx.Calls);
    }

    [Fact]
    public async Task Max_tickets_per_booking_is_allowed()
    {
        _events.Events["evt-big"] = new Event("evt-big", "Big", "Arena", DateTime.UtcNow, 100, 100, 1000);
        var booking = await _service.CreateBookingAsync(
            new CreateBookingRequest("evt-big", "a@example.com", BookingService.MaxTicketsPerBooking), default);
        Assert.Equal(10, booking.Quantity);
    }
}
