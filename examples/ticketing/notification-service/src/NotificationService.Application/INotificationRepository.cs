using NotificationService.Domain;

namespace NotificationService.Application;

public interface INotificationRepository
{
    /// <summary>Inserts the notification; returns false if one with the same EventId already exists.</summary>
    Task<bool> TryInsertAsync(Notification notification, CancellationToken ct);
    Task<IReadOnlyList<Notification>> ListByEmailAsync(string email, CancellationToken ct);
}
