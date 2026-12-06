using EventPublisher.Application;
using EventPublisher.Domain;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace EventPublisher.Tests;

public class BacklogMonitorTests
{
    [Theory]
    [InlineData(0, 1000, false)]
    [InlineData(999, 1000, false)]
    [InlineData(1000, 1000, true)]
    [InlineData(5000, 1000, true)]
    [InlineData(5000, 0, false)] // threshold 0 disables the alert
    public void Threshold_is_inclusive(long pending, int threshold, bool expected)
    {
        Assert.Equal(expected, BacklogMonitor.IsAboveThreshold(pending, threshold));
    }

    [Fact]
    public async Task Logs_info_below_threshold_and_records_state()
    {
        var (monitor, logger, state) = Create(pending: 2, threshold: 3);

        var snapshot = await monitor.CheckOnceAsync(default);

        Assert.Equal(2, snapshot.Pending);
        Assert.False(snapshot.AboveThreshold);
        Assert.Same(snapshot, state.Last);
        Assert.DoesNotContain(logger.Entries, e => e.Level == LogLevel.Error);
        Assert.Contains(logger.Entries, e => e.Level == LogLevel.Information && e.Message.Contains("pending=2"));
    }

    [Fact]
    public async Task Logs_error_with_stable_event_id_at_threshold()
    {
        var (monitor, logger, _) = Create(pending: 3, threshold: 3);

        var snapshot = await monitor.CheckOnceAsync(default);

        Assert.True(snapshot.AboveThreshold);
        var alert = Assert.Single(logger.Entries, e => e.Level == LogLevel.Error);
        Assert.Equal(5001, alert.EventId.Id);
        Assert.Equal("OutboxBacklogAlert", alert.EventId.Name);
    }

    [Fact]
    public async Task Counts_only_the_replicas_own_partitions()
    {
        var store = new FakeOutboxStore();
        store.Add(("a", 0, 0), ("b", 1, 0), ("c", 2, 0), ("d", 3, 0), ("e", 5, 0));
        Assert.Equal(3, await store.CountPendingAsync(new ReplicaContext(1, 2), default));
        Assert.Equal(2, await store.CountPendingAsync(new ReplicaContext(0, 2), default));
    }

    private static (BacklogMonitor, ListLogger<BacklogMonitor>, BacklogState) Create(int pending, int threshold)
    {
        var store = new FakeOutboxStore();
        store.Add(Enumerable.Range(0, pending).Select(i => $"m{i}").ToArray());
        var logger = new ListLogger<BacklogMonitor>();
        var state = new BacklogState();
        var monitor = new BacklogMonitor(store, new ReplicaContext(0, 1), state, TimeProvider.System,
            Options.Create(new RelayOptions { BacklogAlertThreshold = threshold }), logger);
        return (monitor, logger, state);
    }
}

internal sealed class ListLogger<T> : ILogger<T>
{
    public List<(LogLevel Level, EventId EventId, string Message)> Entries { get; } = new();

    public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
    public bool IsEnabled(LogLevel logLevel) => true;

    public void Log<TState>(LogLevel logLevel, EventId eventId, TState state, Exception? exception, Func<TState, Exception?, string> formatter) =>
        Entries.Add((logLevel, eventId, formatter(state, exception)));
}
