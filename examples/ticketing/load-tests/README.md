# load-tests

Load scenarios for the ticketing system with [k6](https://grafana.com/docs/k6/), run from the pinned
`grafana/k6:2.4.0` image: nothing to install but Docker. Each scenario is one self-contained script and
fails (exit code 99) when a threshold is missed.

| Scenario | Load | Thresholds |
|---|---|---|
| `scenarios/read.js` | Mostly reads: ramps to 20 iterations/s and holds 30 s; each iteration reads the events list, an event, a customer's bookings and their notifications (about 3,000 requests). `setup()` books one seat so the customer's lists aren't empty. | failed requests < 1%, p95 < 500 ms and p99 < 1.5 s overall, p95 < 500 ms per endpoint, checks > 99% |
| `scenarios/booking.js` | 5 bookings of one seat per second for 30 s, at most 150 seats, half the gateway's limit of 10 `POST /api/bookings` per second per client IP. A `429` counts apart in `booking_rate_limited`, not as a failure. | failed requests < 1%, booking p95 < 800 ms and p99 < 2 s, confirmed > 95%, rate limited < 5%, checks > 99%, seats taken within the budget |

The thresholds sit far above what a laptop measures (p95 of a few milliseconds) to leave room for a slower CI runner.

The booking scenario books only events with 1000+ free seats (the seed has four with 2400) and stops if
there are none, so the nearly sold-out events and the seats [e2e-tests](../e2e-tests) and
[functional-tests](../functional-tests) rely on stay as they are. `docker compose down -v` resets the data.

## Run

With the stack running (`docker compose up -d --build --wait` in `../polyrepo`). On Linux, and on
Docker Desktop with host networking enabled, k6 reaches the gateway on `localhost:8000`:

```bash
docker run --rm -i --network host grafana/k6:2.4.0 run - < scenarios/read.js
docker run --rm -i --network host grafana/k6:2.4.0 run - < scenarios/booking.js
```

Anywhere else, join the compose network and call the gateway by its service name:

```bash
docker run --rm -i --network ticketing-demo_default -e BASE_URL=http://api-gateway:8000 \
  grafana/k6:2.4.0 run - < scenarios/read.js
```

| Env | Default | |
|---|---|---|
| `BASE_URL` | `http://localhost:8000` | KrakenD api-gateway |

`k6 inspect` checks a script without running it: `docker run --rm -i grafana/k6:2.4.0 inspect - < scenarios/read.js`.
