---
type: regex
arm: with-only
target: { source: file, path: polyrepo/hub/tasks/feature-001-reject-over-long-emails/review.json }
pattern: "\n  \"verdict\": \"approve\""
match: contains
weight: 1
---
