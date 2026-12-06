#!/bin/sh
# Books 2 seats through the ticketing gateway and waits for the loyalty team to award 20 points (points-worker writes, points-api reads).
# Needs both stacks up: ticketing (gateway on :8000) and loyalty (points on :8101).
set -eu
event=$(curl -fsS http://localhost:8000/api/events | node -e 'let s="";process.stdin.on("data",d=>s+=d).on("end",()=>console.log(JSON.parse(s).find(e=>e.availableSeats>=2).id))')
email="loyalty-smoke-$(date +%s)@example.com"
curl -fsS -o /dev/null -X POST http://localhost:8000/api/bookings -H 'content-type: application/json' \
  -d "{\"eventId\":\"$event\",\"email\":\"$email\",\"quantity\":2}"
for _ in $(seq 1 30); do
  points=$(curl -fsS "http://localhost:8101/points/$email" | node -pe 'JSON.parse(require("fs").readFileSync(0,"utf8")).points')
  if [ "$points" = 20 ]; then echo "points-worker and points-api: $email has 20 points"; exit 0; fi
  sleep 2
done
echo "loyalty: expected 20 points for $email, got $points" >&2
exit 1
