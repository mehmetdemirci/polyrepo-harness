using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Options;
using MongoDB.Driver;
using NotificationService.Application;

namespace NotificationService.Infrastructure;

public static class ServiceCollectionExtensions
{
    /// <summary>Binds the Mongo section and registers the MongoDB notification repository. Used by both hosts.</summary>
    public static IServiceCollection AddNotificationStore(this IServiceCollection services, IConfiguration config)
    {
        services.Configure<MongoOptions>(config.GetSection(MongoOptions.SectionName));

        services.AddSingleton<IMongoClient>(sp =>
            new MongoClient(sp.GetRequiredService<IOptions<MongoOptions>>().Value.ConnectionString));
        services.AddSingleton(sp =>
            sp.GetRequiredService<IMongoClient>().GetDatabase(sp.GetRequiredService<IOptions<MongoOptions>>().Value.Database));
        services.AddSingleton<MongoNotificationRepository>();
        services.AddSingleton<INotificationRepository>(sp => sp.GetRequiredService<MongoNotificationRepository>());
        return services;
    }

    /// <summary>Binds the RabbitMq section and registers the <c>booking.created</c> consumer. Used by the Worker host only.</summary>
    public static IServiceCollection AddBookingCreatedConsumer(this IServiceCollection services, IConfiguration config)
    {
        services.Configure<RabbitMqOptions>(config.GetSection(RabbitMqOptions.SectionName));
        services.AddHostedService<RabbitMqConsumer>();
        return services;
    }
}
