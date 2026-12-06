namespace EventPublisher.Application;

/// <summary>Settings of the relay and backlog use cases (config section <c>Outbox</c>).</summary>
public sealed class RelayOptions
{
    public const string SectionName = "Outbox";

    /// <summary>Number of event-publisher replicas sharing the outbox. All replicas must agree.</summary>
    public int ReplicaCount { get; set; } = 1;
    public int BatchSize { get; set; } = 50;
    public TimeSpan PollInterval { get; set; } = TimeSpan.FromSeconds(1);
    public TimeSpan MaxBackoff { get; set; } = TimeSpan.FromSeconds(30);

    /// <summary>How often this replica counts its pending outbox documents.</summary>
    public TimeSpan BacklogCheckInterval { get; set; } = TimeSpan.FromSeconds(15);

    /// <summary>Pending count at or above which an Error with event id 5001 (OutboxBacklogAlert) is logged.</summary>
    public int BacklogAlertThreshold { get; set; } = 1000;
}
