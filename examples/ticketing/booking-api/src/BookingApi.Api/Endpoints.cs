using BookingApi.Application.Services;

namespace BookingApi.Api;

public static class Endpoints
{
    public static void MapBookingEndpoints(this IEndpointRouteBuilder app)
    {
        app.MapGet("/events", async (BookingService svc, CancellationToken ct) =>
            Results.Ok(await svc.ListEventsAsync(ct)));

        app.MapGet("/events/{id}", async (string id, BookingService svc, CancellationToken ct) =>
            Results.Ok(await svc.GetEventAsync(id, ct)));

        // Body: { "eventId": "...", "email": "...", "quantity": 2 }
        app.MapPost("/bookings", async (CreateBookingRequest request, BookingService svc, CancellationToken ct) =>
        {
            var booking = await svc.CreateBookingAsync(request, ct);
            return Results.Created($"/bookings/{booking.Id}", booking);
        });

        app.MapGet("/bookings", async (string? email, BookingService svc, CancellationToken ct) =>
            Results.Ok(await svc.ListBookingsAsync(email, ct)));
    }
}
