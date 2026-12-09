---
type: regex
arm: with-only
target: { source: file, path: polyrepo/hub/tasks/feature-001-reject-over-long-emails/approval.json }
pattern: "\"closed_at\""
match: contains
weight: 2
---
