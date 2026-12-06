namespace BookingApi.Api;

/// <summary>Propagates (or generates) X-Request-Id and logs one access-log line per request.</summary>
public sealed class RequestIdMiddleware(RequestDelegate next, ILogger<RequestIdMiddleware> logger)
{
    public const string HeaderName = "X-Request-Id";

    public async Task InvokeAsync(HttpContext context)
    {
        var requestId = context.Request.Headers[HeaderName].FirstOrDefault();
        if (string.IsNullOrWhiteSpace(requestId)) requestId = Guid.NewGuid().ToString("N");
        context.Response.OnStarting(() =>
        {
            context.Response.Headers[HeaderName] = requestId;
            return Task.CompletedTask;
        });

        var started = TimeProvider.System.GetTimestamp();
        using (logger.BeginScope(new Dictionary<string, object> { ["requestId"] = requestId }))
        {
            try
            {
                await next(context);
            }
            finally
            {
                logger.LogInformation("{Method} {Path} {Status} {DurationMs}ms",
                    context.Request.Method, context.Request.Path.Value, context.Response.StatusCode,
                    (int)TimeProvider.System.GetElapsedTime(started).TotalMilliseconds);
            }
        }
    }
}
