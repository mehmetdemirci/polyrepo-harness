using System.Buffers.Binary;
using System.Text;

namespace BookingApi.Application.Partitioning;

/// <summary>Hashes raw key bytes. Must be stable across processes, machines and languages.</summary>
public delegate uint HashFunction(ReadOnlySpan<byte> data);

public static class HashFunctions
{
    /// <summary>MurmurHash3 x86 32-bit with seed 0 (the default).</summary>
    public static readonly HashFunction Murmur3_32 = data => Murmur3.Hash32(data, 0);
}

/// <summary>Maps a key to a partition in [0, PartitionCount).</summary>
public interface IPartitioner<in TKey>
{
    int PartitionCount { get; }
    int GetPartition(TKey key);
}

/// <summary>Default key-to-bytes converters. Strings are UTF-8, Guids big-endian (RFC 4122 order), ints little-endian.</summary>
public static class PartitionKeyConverters
{
    public static byte[] FromString(string key) => Encoding.UTF8.GetBytes(key);

    public static byte[] FromGuid(Guid key)
    {
        var bytes = new byte[16];
        key.TryWriteBytes(bytes, bigEndian: true, out _);
        return bytes;
    }

    public static byte[] FromInt32(int key)
    {
        var bytes = new byte[4];
        BinaryPrimitives.WriteInt32LittleEndian(bytes, key);
        return bytes;
    }

    internal static Func<TKey, byte[]>? DefaultFor<TKey>()
    {
        if (typeof(TKey) == typeof(string)) return (Func<TKey, byte[]>)(object)(Func<string, byte[]>)FromString;
        if (typeof(TKey) == typeof(Guid)) return (Func<TKey, byte[]>)(object)(Func<Guid, byte[]>)FromGuid;
        if (typeof(TKey) == typeof(int)) return (Func<TKey, byte[]>)(object)(Func<int, byte[]>)FromInt32;
        return null;
    }
}

/// <summary>Entry point: <c>PartitionerBuilder.For&lt;string&gt;().WithPartitionCount(64).WithHash(HashFunctions.Murmur3_32).Build()</c>.</summary>
public static class PartitionerBuilder
{
    public const int DefaultPartitionCount = 64;

    public static PartitionerBuilder<TKey> For<TKey>() => new();
}

public sealed class PartitionerBuilder<TKey>
{
    private int _partitionCount = PartitionerBuilder.DefaultPartitionCount;
    private HashFunction _hash = HashFunctions.Murmur3_32;
    private Func<TKey, byte[]>? _converter = PartitionKeyConverters.DefaultFor<TKey>();

    public PartitionerBuilder<TKey> WithPartitionCount(int count)
    {
        if (count < 1) throw new ArgumentOutOfRangeException(nameof(count), "Partition count must be >= 1.");
        _partitionCount = count;
        return this;
    }

    public PartitionerBuilder<TKey> WithHash(HashFunction hash)
    {
        _hash = hash ?? throw new ArgumentNullException(nameof(hash));
        return this;
    }

    public PartitionerBuilder<TKey> WithKeyConverter(Func<TKey, byte[]> converter)
    {
        _converter = converter ?? throw new ArgumentNullException(nameof(converter));
        return this;
    }

    /// <summary>Partition values of type <typeparamref name="TSource"/> by a key extracted from them.</summary>
    public KeySelectorPartitionerBuilder<TSource, TKey> WithPartitionKey<TSource>(Func<TSource, TKey> keySelector) =>
        new(this, keySelector);

    public IPartitioner<TKey> Build()
    {
        var converter = _converter ?? throw new InvalidOperationException(
            $"No default key converter for {typeof(TKey).Name}; call WithKeyConverter().");
        return new HashPartitioner<TKey>(_partitionCount, _hash, converter);
    }
}

public sealed class KeySelectorPartitionerBuilder<TSource, TKey>(
    PartitionerBuilder<TKey> inner, Func<TSource, TKey> keySelector)
{
    public IPartitioner<TSource> Build() => new KeySelectorPartitioner<TSource, TKey>(inner.Build(), keySelector);
}

internal sealed class HashPartitioner<TKey>(int partitionCount, HashFunction hash, Func<TKey, byte[]> converter)
    : IPartitioner<TKey>
{
    public int PartitionCount => partitionCount;

    public int GetPartition(TKey key)
    {
        ArgumentNullException.ThrowIfNull(key);
        return (int)(hash(converter(key)) % (uint)partitionCount);
    }
}

/// <summary>Decorator: extracts the partition key from a value, then delegates.</summary>
internal sealed class KeySelectorPartitioner<TSource, TKey>(IPartitioner<TKey> inner, Func<TSource, TKey> keySelector)
    : IPartitioner<TSource>
{
    public int PartitionCount => inner.PartitionCount;
    public int GetPartition(TSource value) => inner.GetPartition(keySelector(value));
}
