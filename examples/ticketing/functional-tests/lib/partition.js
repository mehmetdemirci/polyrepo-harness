// Which event-publisher replica relays a concert's bookings, computed the way booking-api assigns partitions:
// partition = Murmur3_x86_32(UTF-8 concert id, seed 0) % 64, and replica i of 2 relays partition % 2 == i.
// 64 is booking-api's Outbox:PartitionCount, 2 is event-publisher's Outbox:ReplicaCount in docker compose.
export const PARTITION_COUNT = 64;
export const REPLICA_COUNT = 2;

export function murmur3(bytes, seed = 0) {
  const c1 = 0xcc9e2d51;
  const c2 = 0x1b873593;
  let h = seed >>> 0;
  const blocks = bytes.length >> 2;
  for (let i = 0; i < blocks; i++) {
    const o = i * 4;
    let k = bytes[o] | (bytes[o + 1] << 8) | (bytes[o + 2] << 16) | (bytes[o + 3] << 24);
    k = Math.imul(k, c1);
    k = (k << 15) | (k >>> 17);
    k = Math.imul(k, c2);
    h ^= k;
    h = (h << 13) | (h >>> 19);
    h = (Math.imul(h, 5) + 0xe6546b64) | 0;
  }
  const tail = blocks * 4;
  let k1 = 0;
  switch (bytes.length & 3) {
    case 3: k1 ^= bytes[tail + 2] << 16; // falls through
    case 2: k1 ^= bytes[tail + 1] << 8; // falls through
    case 1:
      k1 ^= bytes[tail];
      k1 = Math.imul(k1, c1);
      k1 = (k1 << 15) | (k1 >>> 17);
      k1 = Math.imul(k1, c2);
      h ^= k1;
  }
  h ^= bytes.length;
  h ^= h >>> 16;
  h = Math.imul(h, 0x85ebca6b);
  h ^= h >>> 13;
  h = Math.imul(h, 0xc2b2ae35);
  h ^= h >>> 16;
  return h >>> 0;
}

export const partitionOf = (concertId) => murmur3(new TextEncoder().encode(concertId)) % PARTITION_COUNT;
export const replicaOf = (concertId) => partitionOf(concertId) % REPLICA_COUNT;
