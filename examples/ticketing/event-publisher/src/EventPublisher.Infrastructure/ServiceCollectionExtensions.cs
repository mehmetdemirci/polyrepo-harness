using EventPublisher.Application;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Options;
using MongoDB.Driver;

namespace EventPublisher.Infrastructure;

public static class ServiceCollectionExtensions
{
    /// <summary>Binds the Mongo, RabbitMq and Outbox sections and registers the MongoDB outbox store and the RabbitMQ publisher.</summary>
    public static IServiceCollection AddInfrastructure(this IServiceCollection services, IConfiguration config)
    {
        services.Configure<MongoOptions>(config.GetSection(MongoOptions.SectionName));
        services.Configure<RabbitMqOptions>(config.GetSection(RabbitMqOptions.SectionName));
        services.Configure<RelayOptions>(config.GetSection(RelayOptions.SectionName));

        services.AddSingleton<IMongoClient>(sp =>
            new MongoClient(sp.GetRequiredService<IOptions<MongoOptions>>().Value.ConnectionString));
        services.AddSingleton(sp =>
            sp.GetRequiredService<IMongoClient>().GetDatabase(sp.GetRequiredService<IOptions<MongoOptions>>().Value.Database));
        services.AddSingleton<IOutboxStore, MongoOutboxStore>();
        services.AddSingleton<IMessagePublisher, RabbitMqPublisher>();
        return services;
    }
}
