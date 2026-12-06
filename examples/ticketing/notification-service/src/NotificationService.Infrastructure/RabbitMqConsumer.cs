using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using NotificationService.Application;
using RabbitMQ.Client;
using RabbitMQ.Client.Events;

namespace NotificationService.Infrastructure;

/// <summary>
/// Consumes <c>booking.created</c> from queue <c>notifications.booking-created</c>
/// (bound to the <c>ticketing.events</c> topic exchange) with manual acks and prefetch.
/// Rejected messages are dead-lettered to <c>notifications.booking-created.dlq</c>.
/// </summary>
public sealed class RabbitMqConsumer(
    IOptions<RabbitMqOptions> options,
    IServiceProvider services,
    ILogger<RabbitMqConsumer> logger) : BackgroundService
{
    private IConnection? _connection;
    private IChannel? _channel;

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        var handler = services.GetRequiredService<BookingCreatedHandler>();
        await services.GetRequiredService<MongoNotificationRepository>().EnsureIndexesAsync(stoppingToken);

        var factory = new ConnectionFactory
        {
            Uri = new Uri(options.Value.Uri),
            AutomaticRecoveryEnabled = true,
            ClientProvidedName = "notification-worker",
        };

        for (var attempt = 1; _connection is null; attempt++)
        {
            try
            {
                _connection = await factory.CreateConnectionAsync(stoppingToken);
            }
            catch (Exception ex) when (!stoppingToken.IsCancellationRequested)
            {
                logger.LogWarning(ex, "RabbitMQ not reachable (attempt {Attempt}), retrying", attempt);
                await Task.Delay(TimeSpan.FromSeconds(Math.Min(attempt * 2, 15)), stoppingToken);
            }
        }

        var channel = _channel = await _connection.CreateChannelAsync(cancellationToken: stoppingToken);
        await DeclareTopologyAsync(channel, stoppingToken);
        await channel.BasicQosAsync(prefetchSize: 0, prefetchCount: options.Value.PrefetchCount, global: false, stoppingToken);

        var consumer = new AsyncEventingBasicConsumer(channel);
        consumer.ReceivedAsync += async (_, ea) =>
        {
            var messageId = ea.BasicProperties.MessageId;
            try
            {
                var outcome = await handler.HandleAsync(messageId, ea.Body, stoppingToken);
                if (outcome == HandleOutcome.Rejected)
                    await channel.BasicNackAsync(ea.DeliveryTag, multiple: false, requeue: false); // → DLQ
                else
                    await channel.BasicAckAsync(ea.DeliveryTag, multiple: false);
            }
            catch (Exception ex)
            {
                // Transient failure (e.g. MongoDB down): requeue and retry later.
                logger.LogError(ex, "Handling message {MessageId} failed; requeueing", messageId);
                await Task.Delay(TimeSpan.FromSeconds(1));
                await channel.BasicNackAsync(ea.DeliveryTag, multiple: false, requeue: true);
            }
        };
        await channel.BasicConsumeAsync(Topology.Queue, autoAck: false, consumer, stoppingToken);
        logger.LogInformation("Consuming {Queue} (prefetch {Prefetch})", Topology.Queue, options.Value.PrefetchCount);

        await Task.Delay(Timeout.Infinite, stoppingToken).ContinueWith(_ => { });
    }

    private static async Task DeclareTopologyAsync(IChannel channel, CancellationToken ct)
    {
        await channel.ExchangeDeclareAsync(Topology.EventsExchange, ExchangeType.Topic, durable: true, autoDelete: false, cancellationToken: ct);

        await channel.ExchangeDeclareAsync(Topology.DeadLetterExchange, ExchangeType.Direct, durable: true, autoDelete: false, cancellationToken: ct);
        await channel.QueueDeclareAsync(Topology.DeadLetterQueue, durable: true, exclusive: false, autoDelete: false, cancellationToken: ct);
        await channel.QueueBindAsync(Topology.DeadLetterQueue, Topology.DeadLetterExchange, routingKey: Topology.DeadLetterQueue, cancellationToken: ct);

        await channel.QueueDeclareAsync(Topology.Queue, durable: true, exclusive: false, autoDelete: false,
            arguments: new Dictionary<string, object?>
            {
                ["x-dead-letter-exchange"] = Topology.DeadLetterExchange,
                ["x-dead-letter-routing-key"] = Topology.DeadLetterQueue,
            },
            cancellationToken: ct);
        await channel.QueueBindAsync(Topology.Queue, Topology.EventsExchange, Topology.BookingCreatedRoutingKey, cancellationToken: ct);
    }

    public override async Task StopAsync(CancellationToken cancellationToken)
    {
        await base.StopAsync(cancellationToken);
        try { if (_channel is not null) await _channel.CloseAsync(cancellationToken); } catch { /* shutting down */ }
        try { if (_connection is not null) await _connection.CloseAsync(cancellationToken); } catch { /* shutting down */ }
    }

    public override void Dispose()
    {
        _channel?.Dispose();
        _connection?.Dispose();
        base.Dispose();
    }
}
