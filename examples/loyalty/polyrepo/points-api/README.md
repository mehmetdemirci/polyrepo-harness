# points-api

A customer's loyalty points balance.

- `GET /points/{email}` → `{ "email": "...", "points": 30 }`; 400 without a valid email, 503 when MongoDB is down. `GET /healthz`.
- `GET /points/{email}/history?limit=` → `{ "email": "...", "history": [{ "bookingId", "eventId", "points", "awardedAt" }] }`: one entry per booking, newest first, `awardedAt` ISO 8601. `limit` defaults to 100, also when empty (`?limit=`); otherwise an integer from 1 to 500, else 400. An unknown member gets an empty list.
- Listens on `PORT` (default 8101) and reads MongoDB at `MONGO_URI`.

```bash
npm ci
npm test
npm start
```
