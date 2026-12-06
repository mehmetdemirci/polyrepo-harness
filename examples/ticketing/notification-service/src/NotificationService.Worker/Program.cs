using NotificationService.Application;
using NotificationService.Infrastructure;

// Write side: consumes booking.created and stores one notification per booking. No HTTP here.
var builder = Host.CreateApplicationBuilder(args);
builder.Logging.ClearProviders().AddJsonConsole();

builder.Services.AddSingleton(TimeProvider.System);
builder.Services.AddSingleton<BookingCreatedHandler>();
builder.Services.AddNotificationStore(builder.Configuration);
builder.Services.AddBookingCreatedConsumer(builder.Configuration);

builder.Build().Run();
