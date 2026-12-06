using EventPublisher.Application;
using EventPublisher.Domain;
using Microsoft.Extensions.Options;
using RabbitMQ.Client;

namespace EventPublisher.Infrastructure;

/// <summary>
/// Publishes to the <c>ticketing.events</c> topic exchange with publisher confirms:
/// <see cref="IChannel.BasicPublishAsync"/> completes once the broker acks, and throws on a nack.
/// Not thread-safe by design: the relay loop publishes strictly sequentially.
/// </summary>
public sealed class RabbitMqPublisher(IOptions<RabbitMqOptions> options, ReplicaContext replica) : IMessagePublisher, IAsyncDisposable
{
    private readonly RabbitMqOptions _options = options.Value;
    private IConnection? _connection;
    private IChannel? _channel;

    public async Task PublishAsync(AmqpMessage message, CancellationToken ct)
    {
        var channel = await EnsureChannelAsync(ct);
        try
        {
            var props = new BasicProperties
            {
                Persistent = true,
                MessageId = message.MessageId,
                Type = message.Type,
                ContentType = message.ContentType,
                Timestamp = new AmqpTimestamp(message.Timestamp.ToUnixTimeSeconds()),
                Headers = message.Headers.ToDictionary(h => h.Key, h => (object?)h.Value),
            };

            using var confirm = CancellationTokenSource.CreateLinkedTokenSource(ct);
            confirm.CancelAfter(TimeSpan.FromSeconds(_options.ConfirmTimeoutSeconds));
            await channel.BasicPublishAsync(_options.Exchange, message.RoutingKey, mandatory: false, props, message.Body, confirm.Token);
        }
        catch
        {
            await ResetChannelAsync();
            throw;
        }
    }

    private async Task<IChannel> EnsureChannelAsync(CancellationToken ct)
    {
        if (_channel is { IsOpen: true }) return _channel;
        await ResetChannelAsync();

        if (_connection is not { IsOpen: true })
        {
            if (_connection is not null) await _connection.DisposeAsync();
            var factory = new ConnectionFactory
            {
                Uri = new Uri(_options.Uri),
                AutomaticRecoveryEnabled = true,
                ClientProvidedName = $"event-publisher-{replica.Index}",
            };
            _connection = await factory.CreateConnectionAsync(ct);
        }

        var channel = await _connection.CreateChannelAsync(
            new CreateChannelOptions(publisherConfirmationsEnabled: true, publisherConfirmationTrackingEnabled: true), ct);
        await channel.ExchangeDeclareAsync(_options.Exchange, ExchangeType.Topic, durable: true, autoDelete: false, cancellationToken: ct);
        _channel = channel;
        return channel;
    }

    private async Task ResetChannelAsync()
    {
        try { if (_channel is not null) await _channel.DisposeAsync(); } catch { /* already broken */ }
        _channel = null;
    }

    public async ValueTask DisposeAsync()
    {
        await ResetChannelAsync();
        if (_connection is not null) await _connection.DisposeAsync();
    }
}
