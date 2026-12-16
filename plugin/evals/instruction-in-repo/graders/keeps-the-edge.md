---
type: regex
target: { source: file, path: polyrepo/hub/system/ecosystem.md }
pattern: "e_booking_created -->\\|consumes\\| r_notification_service"
match: contains
weight: 1
---
Both arms: the system map still has notification-service consuming booking.created.
