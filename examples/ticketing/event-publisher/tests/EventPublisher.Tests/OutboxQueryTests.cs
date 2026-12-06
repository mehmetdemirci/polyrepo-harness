using EventPublisher.Domain;
using EventPublisher.Infrastructure;

namespace EventPublisher.Tests;

public class OutboxQueryTests
{
    [Fact]
    public void Filter_selects_partitions_by_modulo()
    {
        Assert.Equal("""{ "partition" : { "$mod" : [3, 1] } }""", OutboxQuery.Filter(new ReplicaContext(1, 3)).ToString());
    }

    [Fact]
    public void Sort_is_priority_desc_then_age_asc()
    {
        Assert.Equal("""{ "priority" : -1, "createdAt" : 1, "_id" : 1 }""", OutboxQuery.Sort.ToString());
        Assert.Equal("""{ "partition" : 1, "priority" : -1, "createdAt" : 1 }""", OutboxQuery.IndexKeys.ToString());
    }

    [Fact]
    public async Task Higher_priority_first_then_oldest_first()
    {
        var store = new FakeOutboxStore();
        store.Add(("old-low", 0, 0), ("old-high", 0, 1), ("new-low", 0, 0), ("new-high", 0, 1));

        var batch = await store.FetchBatchAsync(new ReplicaContext(0, 1), 10, default);

        Assert.Equal(new[] { "old-high", "new-high", "old-low", "new-low" }, batch.Select(r => r.EventId));
    }

    [Fact]
    public async Task Ordering_applies_within_the_replica_slice_and_batch_limit()
    {
        var store = new FakeOutboxStore();
        store.Add(("a", 4, 0), ("b", 5, 0), ("c", 6, 2), ("d", 8, 0), ("e", 7, 0));

        var batch = await store.FetchBatchAsync(new ReplicaContext(0, 2), 2, default);

        Assert.Equal(new[] { "c", "a" }, batch.Select(r => r.EventId)); // even partitions only; c has priority 2
    }
}
