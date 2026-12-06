using System.Text;
using BookingApi.Application.Contracts;
using BookingApi.Application.Partitioning;

namespace BookingApi.Tests;

public class PartitioningTests
{
    // Reference vectors for MurmurHash3_x86_32.
    [Theory]
    [InlineData("", 0u, 0x00000000u)]
    [InlineData("", 1u, 0x514E28B7u)]
    [InlineData("", 0xffffffffu, 0x81F16F39u)]
    [InlineData("a", 0u, 0x3C2569B2u)]
    [InlineData("test", 0u, 0xBA6BD213u)]
    [InlineData("hello", 0u, 0x248BFA47u)]
    [InlineData("Hello, world!", 0u, 0xC0363E43u)]
    [InlineData("Hello, world!", 1234u, 0xFAF6CDB3u)]
    [InlineData("The quick brown fox jumps over the lazy dog", 0u, 0x2E4FF723u)]
    public void Murmur3_matches_reference_vectors_for_strings(string input, uint seed, uint expected)
    {
        Assert.Equal(expected, Murmur3.Hash32(Encoding.UTF8.GetBytes(input), seed));
    }

    [Theory]
    [InlineData(new byte[] { 0x00, 0x00, 0x00, 0x00 }, 0u, 0x2362F9DEu)]
    [InlineData(new byte[] { 0x21, 0x43, 0x65, 0x87 }, 0u, 0xF55B516Bu)]
    [InlineData(new byte[] { 0x21, 0x43, 0x65, 0x87 }, 0x5082EDEEu, 0x2362F9DEu)]
    [InlineData(new byte[] { 0x21, 0x43, 0x65 }, 0u, 0x7E4A8634u)]
    [InlineData(new byte[] { 0x21, 0x43 }, 0u, 0xA0F7B07Au)]
    [InlineData(new byte[] { 0x21 }, 0u, 0x72661CF4u)]
    public void Murmur3_matches_reference_vectors_for_bytes(byte[] input, uint seed, uint expected)
    {
        Assert.Equal(expected, Murmur3.Hash32(input, seed));
    }

    [Fact]
    public void String_partition_is_hash_mod_count_and_stable()
    {
        var partitioner = PartitionerBuilder.For<string>().WithPartitionCount(64).WithHash(HashFunctions.Murmur3_32).Build();

        Assert.Equal(64, partitioner.PartitionCount);
        Assert.Equal((int)(0x248BFA47u % 64), partitioner.GetPartition("hello"));
        // Same key, same partition, every time (and in every process: no string.GetHashCode()).
        Assert.Equal(partitioner.GetPartition("evt-harbor-lights"), partitioner.GetPartition("evt-harbor-lights"));
    }

    [Theory]
    [InlineData(1)]
    [InlineData(7)]
    [InlineData(64)]
    [InlineData(1000)]
    public void Partitions_are_always_in_range(int count)
    {
        var strings = PartitionerBuilder.For<string>().WithPartitionCount(count).Build();
        var guids = PartitionerBuilder.For<Guid>().WithPartitionCount(count).Build();
        var ints = PartitionerBuilder.For<int>().WithPartitionCount(count).Build();
        for (var i = -500; i < 500; i++)
        {
            Assert.InRange(strings.GetPartition($"key-{i}"), 0, count - 1);
            Assert.InRange(guids.GetPartition(Guid.NewGuid()), 0, count - 1);
            Assert.InRange(ints.GetPartition(i), 0, count - 1);
        }
    }

    [Fact]
    public void Keys_spread_over_partitions()
    {
        var partitioner = PartitionerBuilder.For<string>().WithPartitionCount(8).Build();
        var used = Enumerable.Range(0, 200).Select(i => partitioner.GetPartition($"evt-{i}")).Distinct().Count();
        Assert.Equal(8, used);
    }

    [Fact]
    public void Int_and_guid_keys_use_documented_byte_layout()
    {
        var ints = PartitionerBuilder.For<int>().WithPartitionCount(1 << 30).Build();
        Assert.Equal((int)(0xF55B516Bu % (1u << 30)), ints.GetPartition(unchecked((int)0x87654321))); // LE bytes 21 43 65 87

        var guid = Guid.Parse("00112233-4455-6677-8899-aabbccddeeff");
        var bigEndian = Convert.FromHexString("00112233445566778899aabbccddeeff");
        var guids = PartitionerBuilder.For<Guid>().WithPartitionCount(1 << 30).Build();
        Assert.Equal((int)(Murmur3.Hash32(bigEndian) % (1u << 30)), guids.GetPartition(guid));
    }

    [Fact]
    public void Key_selector_decorator_partitions_by_selected_key()
    {
        var byConcert = PartitionerBuilder.For<string>().WithPartitionCount(64)
            .WithPartitionKey<BookingCreated>(e => e.EventId).Build();
        var plain = PartitionerBuilder.For<string>().WithPartitionCount(64).Build();

        var a = new BookingCreated("b-1", "evt-neon-garden", "a@example.com", 1, "2026-01-01T00:00:00.000Z");
        var b = new BookingCreated("b-2", "evt-neon-garden", "z@example.com", 9, "2026-02-02T00:00:00.000Z");

        Assert.Equal(plain.GetPartition("evt-neon-garden"), byConcert.GetPartition(a));
        Assert.Equal(byConcert.GetPartition(a), byConcert.GetPartition(b)); // same concert => same partition
        Assert.Equal(64, byConcert.PartitionCount);
    }

    [Fact]
    public void Custom_hash_and_converter_are_used()
    {
        var p = PartitionerBuilder.For<DateOnly>()
            .WithPartitionCount(10)
            .WithKeyConverter(d => BitConverter.GetBytes(d.DayNumber))
            .WithHash(_ => 42u)
            .Build();
        Assert.Equal(2, p.GetPartition(DateOnly.MinValue));
    }

    [Fact]
    public void Unsupported_key_type_without_converter_fails_fast()
    {
        Assert.Throws<InvalidOperationException>(() => PartitionerBuilder.For<DateOnly>().Build());
        Assert.Throws<ArgumentOutOfRangeException>(() => PartitionerBuilder.For<string>().WithPartitionCount(0));
    }
}
