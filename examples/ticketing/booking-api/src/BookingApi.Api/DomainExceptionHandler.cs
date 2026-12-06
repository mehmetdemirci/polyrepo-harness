using BookingApi.Domain;
using Microsoft.AspNetCore.Diagnostics;
using Microsoft.AspNetCore.Mvc;

namespace BookingApi.Api;

/// <summary>Maps domain exceptions to RFC 7807 problem details: 400 / 404 / 409.</summary>
public sealed class DomainExceptionHandler(IProblemDetailsService problemDetails) : IExceptionHandler
{
    public async ValueTask<bool> TryHandleAsync(HttpContext context, Exception exception, CancellationToken ct)
    {
        ProblemDetails? problem = exception switch
        {
            BookingValidationException v => new ValidationProblemDetails(
                new Dictionary<string, string[]> { [v.Field] = [v.Reason] })
            {
                Status = StatusCodes.Status400BadRequest,
                Title = "Validation failed",
            },
            BadHttpRequestException b => new ProblemDetails
            {
                Status = StatusCodes.Status400BadRequest,
                Title = "Malformed request",
                Detail = b.Message,
            },
            EventNotFoundException n => new ProblemDetails
            {
                Status = StatusCodes.Status404NotFound,
                Title = "Event not found",
                Detail = n.Message,
            },
            InsufficientSeatsException s => new ProblemDetails
            {
                Status = StatusCodes.Status409Conflict,
                Title = "Not enough seats",
                Detail = s.Message,
            },
            _ => null,
        };
        if (problem is null) return false;

        context.Response.StatusCode = problem.Status!.Value;
        return await problemDetails.TryWriteAsync(new ProblemDetailsContext
        {
            HttpContext = context,
            ProblemDetails = problem,
            Exception = exception,
        });
    }
}
