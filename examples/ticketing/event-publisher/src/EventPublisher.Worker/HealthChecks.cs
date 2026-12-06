using System.Text.Json;
using EventPublisher.Application;
using EventPublisher.Domain;
using Microsoft.Extensions.Diagnostics.HealthChecks;
using Microsoft.Extensions.Options;

namespace EventPublisher.Worker;

/// <summary>Reports the last backlog count; Degraded (still ready) above the alert threshold.</summary>
public sealed class BacklogHealthCheck(BacklogState state, ReplicaContext replica, IOptions<RelayOptions> options) : IHealthCheck
{
    public Task<HealthCheckResult> CheckHealthAsync(HealthCheckContext context, CancellationToken ct = default)
    {
        var last = state.Last;
        var data = new Dictionary<string, object>
        {
            ["replicaIndex"] = replica.Index,
            ["replicaCount"] = replica.Count,
            ["pending"] = last?.Pending ?? -1,
            ["threshold"] = options.Value.BacklogAlertThreshold,
            ["checkedAt"] = last?.CheckedAt.ToString("O") ?? "never",
        };
        return Task.FromResult(last is { AboveThreshold: true }
            ? HealthCheckResult.Degraded("Outbox backlog above threshold", data: data)
            : HealthCheckResult.Healthy(data: data));
    }
}

public static class HealthResponseWriter
{
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web) { WriteIndented = false };

    public static Task WriteAsync(HttpContext context, HealthReport report)
    {
        context.Response.ContentType = "application/json";
        var body = new
        {
            status = report.Status.ToString(),
            checks = report.Entries.ToDictionary(e => e.Key, e => new
            {
                status = e.Value.Status.ToString(),
                description = e.Value.Description,
                data = e.Value.Data,
            }),
        };
        return context.Response.WriteAsync(JsonSerializer.Serialize(body, Json));
    }
}
