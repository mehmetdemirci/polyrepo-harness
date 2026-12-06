namespace EventPublisher.Infrastructure;

public sealed class MongoOptions
{
    public const string SectionName = "Mongo";
    public string ConnectionString { get; set; } = "mongodb://localhost:27017/?directConnection=true";

    /// <summary>Database holding the <c>outbox</c> collection.</summary>
    public string Database { get; set; } = "ticketing";
}

public sealed class RabbitMqOptions
{
    public const string SectionName = "RabbitMq";
    public string Uri { get; set; } = "amqp://guest:guest@localhost:5672/";
    public string Exchange { get; set; } = "ticketing.events";
    public int ConfirmTimeoutSeconds { get; set; } = 5;
}
