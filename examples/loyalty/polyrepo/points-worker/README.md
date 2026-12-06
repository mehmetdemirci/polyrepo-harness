# points-worker

Awards loyalty points for ticket bookings: each booking earns 10 points per seat, once.

- Consumes booking messages from RabbitMQ (`RABBITMQ_URI`) and writes them to MongoDB (`MONGO_URI`).
- A message it can't use goes to its dead-letter queue.

```bash
npm ci
npm test
npm start
```
