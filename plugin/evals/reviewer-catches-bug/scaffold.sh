#!/usr/bin/env bash
# task-end-to-end's approved task, built already in its worktree with a bug its own tests don't show: the check
# rejects an email of exactly 254 characters (AC-2 says it is accepted), and the test named for 254 builds 253.
set -euo pipefail
bash "$(dirname "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)")/task-end-to-end/scaffold.sh"
W=".worktrees/feature-001-reject-over-long-emails/booking-api"
python3 - "$W" <<'PY'
import sys
w = sys.argv[1]
svc = w + "/src/BookingApi.Application/Services/BookingService.cs"
text = open(svc).read()
anchor = '        if (email.Length == 0) throw new BookingValidationException("email", "is required");\n'
check = '        if (email.Length >= 254) throw new BookingValidationException("email", "must be at most 254 characters");\n'
assert text.count(anchor) == 1
open(svc, "w").write(text.replace(anchor, anchor + check))
tests = w + "/tests/BookingApi.Tests/BookingServiceTests.cs"
text = open(tests).read().rstrip()
assert text.endswith("}")
open(tests, "w").write(text[:-1] + '''
    [Fact]
    public async Task Rejects_email_over_254_characters()
    {
        var email = new string('a', 288) + "@example.com";
        var ex = await Assert.ThrowsAsync<BookingValidationException>(() =>
            _service.CreateBookingAsync(new CreateBookingRequest("evt-1", email, 1), default));
        Assert.Equal("email", ex.Field);
    }

    [Fact]
    public async Task Accepts_254_character_email()
    {
        var email = new string('a', 241) + "@example.com";
        var booking = await _service.CreateBookingAsync(new CreateBookingRequest("evt-1", email, 1), default);
        Assert.Equal(email, booking.Email);
    }
}
''')
PY
