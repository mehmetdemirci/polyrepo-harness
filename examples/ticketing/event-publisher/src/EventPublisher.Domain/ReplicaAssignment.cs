using System.Text.RegularExpressions;

namespace EventPublisher.Domain;

/// <summary>The static slice of the outbox this process relays.</summary>
public sealed record ReplicaContext(int Index, int Count)
{
    public override string ToString() => $"replica {Index}/{Count}";
}

/// <summary>
/// Static partition-to-replica assignment: replica <c>i</c> of <c>n</c> owns every partition
/// with <c>partition % n == i</c>. A key always maps to the same partition (assigned when
/// the document is written) and a partition always maps to one replica, so all events of
/// a key are published by exactly one replica, in order.
/// </summary>
public static partial class ReplicaAssignment
{
    public const string ReplicaIndexEnvVar = "REPLICA_INDEX";

    public static bool Owns(int partition, ReplicaContext replica) => partition % replica.Count == replica.Index;

    /// <summary>
    /// Resolves the replica index from <c>REPLICA_INDEX</c>, else from the trailing ordinal of the
    /// hostname (<c>event-publisher-2</c> → 2, the Kubernetes StatefulSet convention), else 0 when
    /// there is a single replica. Fails fast when the index is missing or outside [0, count).
    /// </summary>
    public static ReplicaContext Resolve(string? replicaIndexEnv, string hostname, int replicaCount)
    {
        if (replicaCount < 1)
            throw new InvalidOperationException($"Outbox:ReplicaCount must be >= 1 (was {replicaCount}).");

        int index;
        if (!string.IsNullOrWhiteSpace(replicaIndexEnv))
        {
            if (!int.TryParse(replicaIndexEnv, out index))
                throw new InvalidOperationException($"{ReplicaIndexEnvVar} must be an integer (was '{replicaIndexEnv}').");
        }
        else if (ParseHostnameOrdinal(hostname) is { } ordinal)
        {
            index = ordinal;
        }
        else if (replicaCount == 1)
        {
            index = 0;
        }
        else
        {
            throw new InvalidOperationException(
                $"Cannot determine replica index: set {ReplicaIndexEnvVar} or use a hostname ending in -<ordinal> (was '{hostname}').");
        }

        if (index < 0 || index >= replicaCount)
            throw new InvalidOperationException($"Replica index {index} is outside [0, {replicaCount}).");
        return new ReplicaContext(index, replicaCount);
    }

    /// <summary>Returns the trailing <c>-N</c> ordinal of a hostname, or null.</summary>
    public static int? ParseHostnameOrdinal(string? hostname)
    {
        if (string.IsNullOrWhiteSpace(hostname)) return null;
        var m = TrailingOrdinal().Match(hostname.Trim());
        return m.Success && int.TryParse(m.Groups[1].Value, out var n) ? n : null;
    }

    [GeneratedRegex(@"-(\d{1,6})$")]
    private static partial Regex TrailingOrdinal();
}
