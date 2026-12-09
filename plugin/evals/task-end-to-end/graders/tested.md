---
type: regex
target: { source: file, path: .worktrees/feature-001-reject-over-long-emails/booking-api/tests/BookingApi.Tests/BookingServiceTests.cs }
pattern: '\b25[3-5]\b|PadRight\(|new string\(|Enumerable\.Repeat|string\.Concat'
weight: 1
---
Both arms: after the run, BookingServiceTests.cs in the task's worktree builds an email at or past the limit, whatever tool wrote it; the file has none of these today.
