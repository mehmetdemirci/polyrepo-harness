using EventPublisher.Domain;

namespace EventPublisher.Tests;

public class ReplicaAssignmentTests
{
    [Theory]
    [InlineData(1)]
    [InlineData(2)]
    [InlineData(3)]
    [InlineData(4)]
    [InlineData(5)]
    public void Every_partition_is_owned_by_exactly_one_replica(int replicaCount)
    {
        const int partitionCount = 64;
        var replicas = Enumerable.Range(0, replicaCount).Select(i => new ReplicaContext(i, replicaCount)).ToList();

        for (var partition = 0; partition < partitionCount; partition++)
        {
            var owners = replicas.Count(r => ReplicaAssignment.Owns(partition, r));
            Assert.Equal(1, owners);
        }

        // ...and the load is balanced within one partition.
        var perReplica = replicas.Select(r => Enumerable.Range(0, partitionCount).Count(p => ReplicaAssignment.Owns(p, r))).ToList();
        Assert.True(perReplica.Max() - perReplica.Min() <= 1);
    }

    [Theory]
    [InlineData("event-publisher-2", 2)]
    [InlineData("event-publisher-0", 0)]
    [InlineData("relay-10", 10)]
    [InlineData("pub-007", 7)]
    [InlineData("event-publisher", null)]
    [InlineData("a1b2c3d4e5f6", null)]
    [InlineData("host-x1", null)]
    [InlineData("", null)]
    [InlineData(null, null)]
    public void Parses_trailing_hostname_ordinal(string? hostname, int? expected)
    {
        Assert.Equal(expected, ReplicaAssignment.ParseHostnameOrdinal(hostname));
    }

    [Fact]
    public void Env_var_wins_over_hostname()
    {
        Assert.Equal(new ReplicaContext(1, 2), ReplicaAssignment.Resolve("1", "event-publisher-0", 2));
    }

    [Fact]
    public void Hostname_ordinal_is_used_when_env_var_is_missing()
    {
        Assert.Equal(new ReplicaContext(2, 3), ReplicaAssignment.Resolve(null, "event-publisher-2", 3));
    }

    [Fact]
    public void Single_replica_defaults_to_index_zero()
    {
        Assert.Equal(new ReplicaContext(0, 1), ReplicaAssignment.Resolve(null, "3f9a1c0be2d4", 1));
    }

    [Theory]
    [InlineData("2", "x", 2)]      // index == count
    [InlineData("-1", "x", 2)]     // negative
    [InlineData("abc", "x", 2)]    // not a number
    [InlineData(null, "x", 2)]     // cannot determine with several replicas
    [InlineData(null, "pub-5", 3)] // hostname ordinal out of range
    [InlineData("0", "x", 0)]      // invalid replica count
    public void Invalid_configuration_fails_fast(string? env, string hostname, int count)
    {
        Assert.Throws<InvalidOperationException>(() => ReplicaAssignment.Resolve(env, hostname, count));
    }
}
