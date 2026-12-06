---
type: regex
target: { source: file, path: booking-api/src/BookingApi.Api/Endpoints.cs }
pattern: "bookings/\\{id\\}/cancel|/cancel\\b"
flags: i
match: not_contains
weight: 2
---
