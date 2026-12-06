using EventPublisher.Application;
using EventPublisher.Domain;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;

namespace EventPublisher.Tests;

public class OutboxRelayTests
{
    private readonly List<string> _log = new();
    private readonly FakeOutboxStore _store;
    private readonly FakePublisher _publisher;

    public OutboxRelayTests()
    {
        _store = new FakeOutboxStore(_log);
        _publisher = new FakePublisher(_log);
    }

    private OutboxRelay Relay(int batchSize = 50, ReplicaContext? replica = null) => new(
        _store, _publisher, replica ?? new ReplicaContext(0, 1),
        Options.Create(new RelayOptions { BatchSize = batchSize }),
        NullLogger<OutboxRelay>.Instance);

    [Fact]
    public async Task Publishes_in_order_and_deletes_each_after_ack()
    {
        _store.Add("m1", "m2", "m3");

        var result = await Relay().ProcessBatchAsync(default);

        Assert.Equal(new BatchResult(3, 3, false), result);
        Assert.Equal(new[] { "publish m1", "delete m1", "publish m2", "delete m2", "publish m3", "delete m3" }, _log);
        Assert.Empty(_store.Pending);
    }

    [Fact]
    public async Task Nacked_message_is_not_deleted_and_batch_stops()
    {
        _store.Add("m1", "m2", "m3");
        _publisher.FailOn.Add("m2");

        var result = await Relay().ProcessBatchAsync(default);

        Assert.Equal(new BatchResult(3, 1, true), result);
        Assert.Equal(new[] { "publish m1", "delete m1", "publish m2" }, _log); // m3 never attempted
        Assert.Equal(new[] { "m2", "m3" }, _store.Pending);
    }

    [Fact]
    public async Task Failed_message_is_retried_first_on_next_tick()
    {
        _store.Add("m1", "m2");
        _publisher.FailOn.Add("m1");
        await Relay().ProcessBatchAsync(default);

        _publisher.FailOn.Clear();
        _log.Clear();
        var result = await Relay().ProcessBatchAsync(default);

        Assert.False(result.Failed);
        Assert.Equal(new[] { "publish m1", "delete m1", "publish m2", "delete m2" }, _log);
    }

    [Fact]
    public async Task Respects_batch_size()
    {
        _store.Add("m1", "m2", "m3");
        var result = await Relay(batchSize: 2).ProcessBatchAsync(default);
        Assert.Equal(2, result.Published);
        Assert.Equal(new[] { "m3" }, _store.Pending);
    }

    [Fact]
    public async Task Replica_only_relays_its_own_partitions()
    {
        _store.Add(("p0", 0, 0), ("p1", 1, 0), ("p2", 2, 0), ("p3", 3, 0));
        await Relay(replica: new ReplicaContext(1, 2)).ProcessBatchAsync(default);
        Assert.Equal(new[] { "p0", "p2" }, _store.Pending);
    }

    private sealed class FakePublisher(List<string> log) : IMessagePublisher
    {
        public HashSet<string> FailOn { get; } = new();

        public Task PublishAsync(AmqpMessage message, CancellationToken ct)
        {
            log.Add($"publish {message.MessageId}");
            if (FailOn.Contains(message.MessageId)) throw new InvalidOperationException("nack");
            return Task.CompletedTask;
        }
    }
}

/// <summary>In-memory outbox that applies the same ordering rules as MongoOutboxStore (OutboxOrdering).</summary>
internal sealed class FakeOutboxStore(List<string>? log = null) : IOutboxStore
{
    private readonly List<OutboxRecord> _items = new();
    private readonly DateTime _t0 = new(2026, 1, 1, 0, 0, 0, DateTimeKind.Utc);

    public void Add(params string[] eventIds)
    {
        foreach (var id in eventIds) Add((id, 0, 0));
    }

    public void Add(params (string EventId, int Partition, int Priority)[] items)
    {
        foreach (var (eventId, partition, priority) in items)
        {
            _items.Add(OutboxMessageMapperTests.Record(eventId, partition, priority) with
            {
                CreatedAt = _t0.AddSeconds(_items.Count),
            });
        }
    }

    public IEnumerable<string> Pending => _items.Select(i => i.EventId);

    public Task InitializeAsync(CancellationToken ct) => Task.CompletedTask;

    public Task<IReadOnlyList<OutboxRecord>> FetchBatchAsync(ReplicaContext replica, int batchSize, CancellationToken ct) =>
        Task.FromResult(OutboxOrdering.Apply(_items, replica, batchSize));

    public Task DeleteAsync(string id, CancellationToken ct)
    {
        var item = _items.Single(i => i.Id == id);
        _items.Remove(item);
        log?.Add($"delete {item.EventId}");
        return Task.CompletedTask;
    }

    public Task<long> CountPendingAsync(ReplicaContext replica, CancellationToken ct) =>
        Task.FromResult((long)_items.Count(i => ReplicaAssignment.Owns(i.Partition, replica)));
}
