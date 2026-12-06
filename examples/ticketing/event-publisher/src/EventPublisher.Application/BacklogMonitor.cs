using EventPublisher.Domain;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace EventPublisher.Application;

/// <summary>Last backlog measurement of this replica (exposed in the readiness response).</summary>
public sealed class BacklogState
{
    private BacklogSnapshot? _last;
    public BacklogSnapshot? Last { get => Volatile.Read(ref _last); set => Volatile.Write(ref _last, value); }
}

public sealed record BacklogSnapshot(int ReplicaIndex, long Pending, bool AboveThreshold, DateTimeOffset CheckedAt);

/// <summary>
/// Counts this replica's pending outbox documents (the Worker runs it every BacklogCheckInterval).
/// Logs Information with {ReplicaIndex, Pending}; when Pending >= BacklogAlertThreshold logs an
/// Error with the stable event id 5001 "OutboxBacklogAlert" so log-based alerts can key on it.
/// </summary>
public sealed class BacklogMonitor(
    IOutboxStore store,
    ReplicaContext replica,
    BacklogState state,
    TimeProvider clock,
    IOptions<RelayOptions> options,
    ILogger<BacklogMonitor> logger)
{
    public static readonly EventId BacklogAlert = new(5001, "OutboxBacklogAlert");

    public static bool IsAboveThreshold(long pending, int threshold) => threshold > 0 && pending >= threshold;

    public async Task<BacklogSnapshot> CheckOnceAsync(CancellationToken ct)
    {
        var pending = await store.CountPendingAsync(replica, ct);
        var snapshot = new BacklogSnapshot(replica.Index, pending,
            IsAboveThreshold(pending, options.Value.BacklogAlertThreshold), clock.GetUtcNow());
        state.Last = snapshot;

        logger.LogInformation("Outbox backlog replica={ReplicaIndex} pending={Pending}", replica.Index, pending);
        if (snapshot.AboveThreshold)
        {
            logger.LogError(BacklogAlert,
                "Outbox backlog alert: replica={ReplicaIndex} pending={Pending} threshold={Threshold}",
                replica.Index, pending, options.Value.BacklogAlertThreshold);
        }
        return snapshot;
    }
}
