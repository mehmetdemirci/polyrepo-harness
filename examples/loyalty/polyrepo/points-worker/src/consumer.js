import amqp from "amqplib";
import { parseBookingCreated, pointsFor } from "./points.js";

// Binds its own queue to the ticketing team's topic exchange; unusable messages go to the dead-letter queue.
export const EXCHANGE = "ticketing.events";
export const ROUTING_KEY = "booking.created";
export const QUEUE = "loyalty.booking-created";
export const DEAD_LETTER_EXCHANGE = "loyalty.dlx";
export const DEAD_LETTER_QUEUE = "loyalty.booking-created.dlq";

/** Handles one message: "ack" when done or already done, "reject" when it can never be handled. */
export async function handle(body, store, log = console) {
  let booking;
  try {
    booking = parseBookingCreated(body);
  } catch (err) {
    log.warn(`rejecting message: ${err.message}`);
    return "reject";
  }
  const awarded = await store.award(booking, pointsFor(booking));
  if (!awarded) log.info(`booking ${booking.bookingId} already earned its points`);
  return "ack";
}

export async function consume(uri, store, log = console) {
  const connection = await amqp.connect(uri);
  const channel = await connection.createChannel();
  await channel.assertExchange(EXCHANGE, "topic", { durable: true });
  await channel.assertExchange(DEAD_LETTER_EXCHANGE, "direct", { durable: true });
  await channel.assertQueue(DEAD_LETTER_QUEUE, { durable: true });
  await channel.bindQueue(DEAD_LETTER_QUEUE, DEAD_LETTER_EXCHANGE, DEAD_LETTER_QUEUE);
  await channel.assertQueue(QUEUE, { durable: true, deadLetterExchange: DEAD_LETTER_EXCHANGE, deadLetterRoutingKey: DEAD_LETTER_QUEUE });
  await channel.bindQueue(QUEUE, EXCHANGE, ROUTING_KEY);
  await channel.prefetch(10);
  await channel.consume(QUEUE, async (msg) => {
    if (!msg) return;
    try {
      (await handle(msg.content, store, log)) === "ack" ? channel.ack(msg) : channel.nack(msg, false, false);
    } catch (err) {
      log.error(`handling failed, requeueing: ${err.message}`); // e.g. MongoDB down
      channel.nack(msg, false, true);
    }
  });
  return connection;
}
