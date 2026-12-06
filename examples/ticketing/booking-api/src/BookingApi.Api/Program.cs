using BookingApi.Api;
using BookingApi.Application.Services;
using BookingApi.Infrastructure;

var builder = WebApplication.CreateBuilder(args);

var port = Environment.GetEnvironmentVariable("PORT") ?? "8001";
builder.WebHost.UseUrls($"http://0.0.0.0:{port}");
builder.Logging.ClearProviders().AddJsonConsole();

builder.Services.AddProblemDetails();
builder.Services.AddExceptionHandler<DomainExceptionHandler>();
builder.Services.AddSingleton(TimeProvider.System);
builder.Services.AddScoped<BookingService>();
builder.Services.AddInfrastructure(builder.Configuration);

var app = builder.Build();

app.UseMiddleware<RequestIdMiddleware>();
app.UseExceptionHandler();

app.MapGet("/healthz", () => Results.Ok(new { status = "ok" }));
app.MapBookingEndpoints();

await InitializeDatabaseAsync(app);
app.Run();

static async Task InitializeDatabaseAsync(WebApplication app)
{
    var initializer = app.Services.GetRequiredService<DatabaseInitializer>();
    for (var attempt = 1; ; attempt++)
    {
        try
        {
            await initializer.InitializeAsync(CancellationToken.None);
            return;
        }
        catch (Exception ex) when (attempt < 10)
        {
            app.Logger.LogWarning(ex, "MongoDB not ready (attempt {Attempt}), retrying", attempt);
            await Task.Delay(TimeSpan.FromSeconds(3));
        }
    }
}
