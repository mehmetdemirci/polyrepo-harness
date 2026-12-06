# Intent — Send SMS as well as email on booking creation

## Problem
A booking confirmation reaches the customer on one channel only. The request is to add SMS next to the email.

## Outcome
[TBD until the questions below are answered] When a booking is created, the customer gets an SMS confirmation as well as the email/notification they get today.

## Affected users and systems
- Customers who book seats.
- Facts found in the hub and code (not assumed):
  - No email is sent today. The notification-service Worker consumes `booking.created` and only stores a notification document, which the web app lists by email (notification-service/src/NotificationService.Application/BookingCreatedHandler.cs; hub/services/notification-service.md).
  - A booking holds only an `email`. No phone number exists in the booking, the `booking.created` payload or the web form (no phone or SMS match in booking-api/src, web/src, notification-service).
- Likely repos: notification-service (consumer), booking-api (booking and outbox payload), web (booking form), api-gateway if the booking route changes, e2e-tests. loyalty points-worker also consumes `booking.created`, so a payload change reaches it.

## Constraints and non-goals
- The `booking.created` payload is duplicated in booking-api and notification-service: tolerant consumers first, then the producer.
- No secrets in the hub or repos; SMS provider keys come from configuration.

## Open questions
- [ ] Where does the phone number come from? (a) the booking form asks for it, it is stored on the booking and added to the `booking.created` payload (recommended); (b) a customer profile elsewhere; (c) a fixed test number in dev only?
- [ ] Is the phone number required on every booking, or optional with SMS sent only when given? Recommend optional, so existing clients and bookings keep working.
- [ ] Which SMS provider, or build behind an interface with a fake/logging sender now and plug the real provider in later? Recommend the interface plus a fake sender first.
- [ ] Today's "email" is a stored notification, not a sent email. Does that count as the email, or should this task also send real emails? Recommend leaving email as is (out of scope).
- [ ] If the SMS fails, what should happen? Recommend: the stored notification is written first, the SMS failure is logged and retried separately, and the notification is never lost.
