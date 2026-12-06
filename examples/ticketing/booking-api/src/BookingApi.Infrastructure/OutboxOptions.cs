namespace BookingApi.Infrastructure;

public sealed class OutboxOptions
{
    public const string SectionName = "Outbox";

    /// <summary>
    /// Number of outbox partitions written into each outbox document (<c>partition</c> field).
    /// Config key <c>Outbox:PartitionCount</c> (env <c>Outbox__PartitionCount</c>).
    /// Changing it re-maps keys to partitions: drain the outbox (or briefly stop whatever
    /// relays it) before changing it, or per-key ordering may break.
    /// </summary>
    public int PartitionCount { get; set; } = 64;
}
