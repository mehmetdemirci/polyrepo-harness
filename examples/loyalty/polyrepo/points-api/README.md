# points-api

A customer's loyalty points balance.

- `GET /points/{email}` → `{ "email": "...", "points": 30 }`; 400 without a valid email, 503 when MongoDB is down. `GET /healthz`.
- Listens on `PORT` (default 8101) and reads MongoDB at `MONGO_URI`.

```bash
npm ci
npm test
npm start
```
