namespace NotificationService.Infrastructure;

public sealed class MongoOptions
{
    public const string SectionName = "Mongo";
    public string ConnectionString { get; set; } = "mongodb://localhost:27017/?directConnection=true";
    public string Database { get; set; } = "notifications";
}

public sealed class RabbitMqOptions
{
    public const string SectionName = "RabbitMq";
    public string Uri { get; set; } = "amqp://guest:guest@localhost:5672/";
    public ushort PrefetchCount { get; set; } = 10;
}

/// <summary>RabbitMQ topology owned by this service.</summary>
public static class Topology
{
    /// <summary>Topic exchange the events are published to (declared here idempotently).</summary>
    public const string EventsExchange = "ticketing.events";
    public const string BookingCreatedRoutingKey = "booking.created";
    public const string Queue = "notifications.booking-created";
    public const string DeadLetterExchange = "notifications.dlx";
    public const string DeadLetterQueue = "notifications.booking-created.dlq";
}
