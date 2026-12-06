using System.Text.Json;
using Microsoft.Extensions.Logging;
using NotificationService.Application.Contracts;
using NotificationService.Domain;

namespace NotificationService.Application;

public enum HandleOutcome
{
    /// <summary>Notification stored: ack.</summary>
    Processed,
    /// <summary>Already handled (redelivery / at-least-once duplicate): ack and skip.</summary>
    Duplicate,
    /// <summary>Unusable message (bad JSON, missing fields or message id): nack without requeue → DLQ.</summary>
    Rejected,
}

/// <summary>Turns a <c>booking.created</c> message into a confirmation notification, idempotently.</summary>
public sealed class BookingCreatedHandler(INotificationRepository notifications, TimeProvider clock, ILogger<BookingCreatedHandler> logger)
{
    public async Task<HandleOutcome> HandleAsync(string? messageId, ReadOnlyMemory<byte> body, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(messageId))
        {
            logger.LogWarning("Rejecting message without message-id");
            return HandleOutcome.Rejected;
        }

        BookingCreated? evt;
        try
        {
            evt = JsonSerializer.Deserialize<BookingCreated>(body.Span);
        }
        catch (JsonException ex)
        {
            logger.LogWarning(ex, "Rejecting message {MessageId}: invalid JSON", messageId);
            return HandleOutcome.Rejected;
        }

        if (evt is null || string.IsNullOrWhiteSpace(evt.BookingId) || string.IsNullOrWhiteSpace(evt.EventId)
            || string.IsNullOrWhiteSpace(evt.Email) || evt.Quantity < 1)
        {
            logger.LogWarning("Rejecting message {MessageId}: missing or invalid fields", messageId);
            return HandleOutcome.Rejected;
        }

        var notification = Notification.BookingConfirmed(
            messageId, evt.BookingId, evt.Email, evt.Quantity, evt.EventId, clock.GetUtcNow().UtcDateTime);

        if (await notifications.TryInsertAsync(notification, ct))
        {
            logger.LogInformation("Notification created for booking {BookingId} (message {MessageId})", evt.BookingId, messageId);
            return HandleOutcome.Processed;
        }

        logger.LogInformation("Duplicate message {MessageId} skipped", messageId);
        return HandleOutcome.Duplicate;
    }
}
