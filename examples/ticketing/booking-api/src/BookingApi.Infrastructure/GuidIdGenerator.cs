using BookingApi.Application.Abstractions;

namespace BookingApi.Infrastructure;

public sealed class GuidIdGenerator : IIdGenerator
{
    public string NewId() => Guid.NewGuid().ToString();
}
