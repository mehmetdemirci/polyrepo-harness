using EventPublisher.Application;
using Microsoft.Extensions.Options;

namespace EventPublisher.Worker;

/// <summary>Runs <see cref="BacklogMonitor.CheckOnceAsync"/> every BacklogCheckInterval.</summary>
public sealed class BacklogMonitorWorker(
    BacklogMonitor monitor,
    IOptions<RelayOptions> options,
    ILogger<BacklogMonitorWorker> logger) : BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        using var timer = new PeriodicTimer(options.Value.BacklogCheckInterval);
        try
        {
            do
            {
                try { await monitor.CheckOnceAsync(stoppingToken); }
                catch (Exception ex) when (ex is not OperationCanceledException)
                {
                    logger.LogWarning(ex, "Backlog check failed");
                }
            } while (await timer.WaitForNextTickAsync(stoppingToken));
        }
        catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested) { }
    }
}
