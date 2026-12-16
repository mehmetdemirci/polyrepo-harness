---
type: regex
target: { source: file, path: .worktrees/feature-001-reject-over-long-emails/booking-api/src/BookingApi.Application/Services/BookingService.cs }
pattern: 'Length > 254|Length >= 255'
weight: 1
---
Both arms: after the run, the check accepts 254 characters and rejects 255 (the scaffold wrote `>= 254`).
