using BookingApi.Application.Abstractions;
using MongoDB.Driver;

namespace BookingApi.Infrastructure;

/// <summary>Holds the session of the transaction running in the current scope (if any).</summary>
public sealed class MongoSessionAccessor
{
    public IClientSessionHandle? Current { get; set; }
}

/// <summary>Runs work inside a MongoDB multi-document transaction (requires a replica set).</summary>
public sealed class MongoTransactionRunner(IMongoClient client, MongoSessionAccessor accessor) : ITransactionRunner
{
    public async Task ExecuteAsync(Func<CancellationToken, Task> work, CancellationToken ct)
    {
        using var session = await client.StartSessionAsync(cancellationToken: ct);
        accessor.Current = session;
        try
        {
            var options = new TransactionOptions(writeConcern: WriteConcern.WMajority);
            // WithTransactionAsync commits, aborts on exception and retries transient errors.
            await session.WithTransactionAsync<bool>(async (_, token) =>
            {
                await work(token);
                return true;
            }, options, ct);
        }
        finally
        {
            accessor.Current = null;
        }
    }
}
