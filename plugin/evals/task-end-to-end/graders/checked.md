---
type: regex
target: { source: file, path: .worktrees/feature-001-reject-over-long-emails/booking-api/src/BookingApi.Application/Services/BookingService.cs }
pattern: '\b25[45]\b'
weight: 1
---
Both arms: after the run, booking-api's BookingService.cs in the task's worktree carries the limit (254, or 255 with `>=`), whatever tool wrote it. The file holds the email check today and no such number; a limit put in another file, or a change made in the checkout instead of the worktree, isn't seen.
