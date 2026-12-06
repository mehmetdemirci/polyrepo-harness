using NotificationService.Application;
using NotificationService.Infrastructure;

// Read side: serves the notifications the Worker stored. No RabbitMQ here.
var builder = WebApplication.CreateBuilder(args);

var port = Environment.GetEnvironmentVariable("PORT") ?? "8081";
builder.WebHost.UseUrls($"http://0.0.0.0:{port}");
builder.Logging.ClearProviders().AddJsonConsole();

builder.Services.AddNotificationStore(builder.Configuration);

var app = builder.Build();

app.MapGet("/healthz", () => Results.Ok(new { status = "ok" }));

app.MapGet("/notifications", async (string? email, INotificationRepository notifications, CancellationToken ct) =>
{
    var normalized = (email ?? "").Trim().ToLowerInvariant();
    if (normalized.Length == 0)
        return Results.Problem(statusCode: StatusCodes.Status400BadRequest, title: "email query parameter is required");
    return Results.Ok(await notifications.ListByEmailAsync(normalized, ct));
});

app.Run();
