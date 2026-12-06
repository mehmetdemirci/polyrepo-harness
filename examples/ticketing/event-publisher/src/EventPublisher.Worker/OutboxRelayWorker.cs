using EventPublisher.Application;
using EventPublisher.Domain;
using Microsoft.Extensions.Options;

namespace EventPublisher.Worker;

/// <summary>
/// Timer-driven relay loop: on every PollInterval tick it drains this replica's outbox (batch after
/// batch while batches come back full). After a failure it waits with exponential backoff
/// (capped at MaxBackoff) before the next attempt.
/// </summary>
public sealed class OutboxRelayWorker(
    OutboxRelay relay,
    IOutboxStore store,
    ReplicaContext replica,
    IOptions<RelayOptions> options,
    ILogger<OutboxRelayWorker> logger) : BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        var opts = options.Value;
        logger.LogInformation("Outbox relay started: replica {ReplicaIndex}/{ReplicaCount} owns partitions where partition % {ReplicaCount} == {ReplicaIndex}",
            replica.Index, replica.Count, replica.Count, replica.Index);

        var storeInitialized = false;
        var failures = 0;
        using var timer = new PeriodicTimer(opts.PollInterval);
        try
        {
            do
            {
                try
                {
                    if (!storeInitialized)
                    {
                        await store.InitializeAsync(stoppingToken); // creates the read index
                        storeInitialized = true;
                    }

                    BatchResult result;
                    do
                    {
                        result = await relay.ProcessBatchAsync(stoppingToken);
                    } while (!result.Failed && result.Fetched >= opts.BatchSize && !stoppingToken.IsCancellationRequested);

                    failures = result.Failed ? failures + 1 : 0;
                }
                catch (Exception ex) when (ex is not OperationCanceledException)
                {
                    failures++;
                    logger.LogWarning(ex, "Outbox poll failed (attempt {Attempt})", failures);
                }

                if (failures > 0) await Task.Delay(Backoff(failures, opts), stoppingToken);
            } while (await timer.WaitForNextTickAsync(stoppingToken));
        }
        catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
        {
            // graceful shutdown
        }
    }

    internal static TimeSpan Backoff(int failures, RelayOptions opts) =>
        TimeSpan.FromSeconds(Math.Min(opts.MaxBackoff.TotalSeconds, Math.Pow(2, Math.Min(failures - 1, 10))));
}
