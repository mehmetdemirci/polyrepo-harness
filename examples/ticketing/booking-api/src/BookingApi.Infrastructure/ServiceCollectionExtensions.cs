using BookingApi.Application.Abstractions;
using BookingApi.Application.Contracts;
using BookingApi.Application.Partitioning;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Options;
using MongoDB.Driver;

namespace BookingApi.Infrastructure;

public static class ServiceCollectionExtensions
{
    public static IServiceCollection AddInfrastructure(this IServiceCollection services, IConfiguration config)
    {
        services.Configure<MongoOptions>(config.GetSection(MongoOptions.SectionName));
        var outbox = config.GetSection(OutboxOptions.SectionName).Get<OutboxOptions>() ?? new OutboxOptions();
        services.AddSingleton(outbox);

        // Write-time partitioner: booking.created events are partitioned by the concert's event id.
        services.AddSingleton(PartitionerBuilder.For<string>()
            .WithPartitionCount(outbox.PartitionCount)
            .WithHash(HashFunctions.Murmur3_32)
            .WithPartitionKey<BookingCreated>(e => e.EventId)
            .Build());

        services.AddSingleton<IMongoClient>(sp =>
            new MongoClient(sp.GetRequiredService<IOptions<MongoOptions>>().Value.ConnectionString));
        services.AddSingleton(sp =>
            sp.GetRequiredService<IMongoClient>().GetDatabase(sp.GetRequiredService<IOptions<MongoOptions>>().Value.Database));

        services.AddScoped<MongoSessionAccessor>();
        services.AddScoped<ITransactionRunner, MongoTransactionRunner>();
        services.AddScoped<IEventRepository, EventRepository>();
        services.AddScoped<IBookingRepository, BookingRepository>();
        services.AddScoped<IOutboxWriter, MongoOutboxWriter>();
        services.AddSingleton<IIdGenerator, GuidIdGenerator>();
        services.AddSingleton<DatabaseInitializer>();
        return services;
    }
}
