using EventPublisher.Application;
using EventPublisher.Domain;
using EventPublisher.Infrastructure;
using EventPublisher.Worker;
using Microsoft.AspNetCore.Diagnostics.HealthChecks;
using Microsoft.Extensions.Diagnostics.HealthChecks;

var builder = WebApplication.CreateBuilder(args);
builder.Logging.ClearProviders().AddJsonConsole();

// Small HTTP surface for liveness/readiness probes only.
var healthPort = Environment.GetEnvironmentVariable("HEALTH_PORT") ?? "8090";
builder.WebHost.UseUrls($"http://0.0.0.0:{healthPort}");

// Fail fast on an invalid static replica assignment.
var relayOptions = builder.Configuration.GetSection(RelayOptions.SectionName).Get<RelayOptions>() ?? new RelayOptions();
ReplicaContext replica;
try
{
    replica = ReplicaAssignment.Resolve(
        Environment.GetEnvironmentVariable(ReplicaAssignment.ReplicaIndexEnvVar),
        Environment.MachineName,
        relayOptions.ReplicaCount);
    if (relayOptions.BatchSize < 1) throw new InvalidOperationException("Outbox:BatchSize must be >= 1.");
}
catch (InvalidOperationException ex)
{
    Console.Error.WriteLine($"event-publisher: invalid configuration: {ex.Message}");
    return 1;
}

builder.Services.AddSingleton(replica);
builder.Services.AddSingleton(TimeProvider.System);
builder.Services.AddInfrastructure(builder.Configuration);
builder.Services.AddSingleton<OutboxRelay>();
builder.Services.AddSingleton<BacklogMonitor>();
builder.Services.AddSingleton<BacklogState>();
builder.Services.AddHostedService<OutboxRelayWorker>();
builder.Services.AddHostedService<BacklogMonitorWorker>();

builder.Services.AddHealthChecks()
    .AddCheck("self", () => HealthCheckResult.Healthy(), tags: ["live"])
    .AddCheck<MongoHealthCheck>("mongo", tags: ["ready"])
    .AddCheck<RabbitMqHealthCheck>("rabbitmq", tags: ["ready"])
    .AddCheck<BacklogHealthCheck>("outbox-backlog", tags: ["ready"]);

var app = builder.Build();
app.MapHealthChecks("/health/live", new HealthCheckOptions
{
    Predicate = c => c.Tags.Contains("live"),
    ResponseWriter = HealthResponseWriter.WriteAsync,
});
app.MapHealthChecks("/health/ready", new HealthCheckOptions
{
    Predicate = c => c.Tags.Contains("ready"),
    ResponseWriter = HealthResponseWriter.WriteAsync,
});

app.Run();
return 0;
